"""
认证路由模块 — 登录、刷新 Token、登出

路由前缀：/api/v1/auth

端点：
- POST /login   — 用户名密码登录，返回 access_token + refresh_token
- POST /refresh — 用 refresh_token 换新 token 对
- POST /logout  — 吊销 refresh_token
"""

import logging

import bcrypt
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    get_user_id_from_refresh_token,
    is_refresh_token_valid,
    revoke_refresh_token,
)
from app.auth.middleware import get_current_user
from app.database import get_service_session
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenPayload, TokenResponse

logger = logging.getLogger("app.auth")

# ─── 密码哈希（直接使用 bcrypt，绕过 passlib 1.7.4 与 bcrypt 5.x 的兼容性问题）───
class _PwdContext:
    """bcrypt 封装，提供 passlib 风格的 hash/verify API。"""

    @staticmethod
    def hash(password: str) -> str:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
        except (ValueError, TypeError):
            return False


_pwd_context = _PwdContext()

# ─── 限流器（登录端点 5 次/分钟）────────────────────────────────────────────────
# 此处创建局部 limiter，挂载到路由；全局限流在 main.py 处理
limiter = Limiter(key_func=get_remote_address)

# ─── 路由注册 ──────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/api/v1/auth", tags=["认证"])


# ─── 请求体模型 ────────────────────────────────────────────────────────────────


class RefreshRequest(BaseModel):
    """刷新 Token 请求体。"""
    refresh_token: str


class LogoutRequest(BaseModel):
    """登出请求体。"""
    refresh_token: str


# ─── 端点实现 ──────────────────────────────────────────────────────────────────


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="用户登录",
    description="验证用户名和密码，成功后颁发 access_token（30 分钟）和 refresh_token（7 天）。",
)
@limiter.limit("5/minute")
async def login(
    request: Request,
    body: LoginRequest,
) -> TokenResponse:
    """
    用户登录端点。

    流程：
    1. 以管理员模式查询 users 表（绕过 RLS，登录不属于任何 client 上下文）
    2. 用 bcrypt 验证密码
    3. 颁发 access_token + refresh_token
    4. 失败时统一返回 401（防止用户名枚举）
    """
    async with get_service_session() as session:
        user = await _get_user_by_username(session, body.username)

    # 用户不存在或密码不匹配均返回相同错误，防止用户名枚举攻击
    if user is None or not _pwd_context.verify(body.password, user.hashed_password):
        logger.warning("登录失败：用户名=%r", body.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 颁发 token
    user_id = str(user.id)
    client_ids = user.client_ids or []
    role = user.role.value if hasattr(user.role, "value") else str(user.role)

    access_token = create_access_token(user_id, role, client_ids)
    refresh_token = await create_refresh_token(user_id)

    logger.info("用户登录成功：user_id=%s role=%s", user_id, role)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="刷新 Token",
    description="使用有效的 refresh_token 换取新的 token 对，旧 refresh_token 同时失效。",
)
async def refresh_token(body: RefreshRequest) -> TokenResponse:
    """
    刷新 Token 端点。

    流程：
    1. 验证 refresh_token 在 Redis 中存在
    2. 从 Redis 取出关联的 user_id
    3. 查询 DB 获取最新用户信息（角色、client_ids 可能已变更）
    4. 吊销旧 refresh_token（单次使用，防止重放攻击）
    5. 颁发新的 access_token + refresh_token
    """
    # 验证 Redis 中存在该 refresh_token
    if not await is_refresh_token_valid(body.refresh_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="refresh_token 无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 从 Redis 取出 user_id
    user_id = await get_user_id_from_refresh_token(body.refresh_token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="refresh_token 无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 查询数据库获取最新用户信息
    async with get_service_session() as session:
        user = await _get_user_by_id(session, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 吊销旧 refresh_token（单次使用机制）
    await revoke_refresh_token(body.refresh_token)

    # 颁发新 token 对
    client_ids = user.client_ids or []
    role = user.role.value if hasattr(user.role, "value") else str(user.role)
    new_access_token = create_access_token(str(user.id), role, client_ids)
    new_refresh_token = await create_refresh_token(str(user.id))

    logger.info("Token 刷新成功：user_id=%s", user_id)
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
    )


@router.post(
    "/logout",
    summary="用户登出",
    description="吊销指定的 refresh_token，需要携带有效的 access_token。",
)
async def logout(
    body: LogoutRequest,
    _current_user: TokenPayload = Depends(get_current_user),
) -> dict[str, str]:
    """
    登出端点。

    要求：
    - Authorization: Bearer <access_token>（由 get_current_user 验证）
    - 请求体包含 refresh_token

    流程：
    1. get_current_user 依赖验证 access_token 合法性
    2. 从 Redis 删除 refresh_token（无论是否存在均静默成功）
    """
    await revoke_refresh_token(body.refresh_token)
    logger.info("用户登出：user_id=%s", _current_user.sub)
    return {"message": "登出成功"}


# ─── 内部辅助函数 ──────────────────────────────────────────────────────────────


async def _get_user_by_username(session: AsyncSession, username: str) -> User | None:
    """按用户名查询 User 对象（admin session，不受 RLS 限制）。"""
    result = await session.execute(
        select(User).where(User.username == username)
    )
    return result.scalar_one_or_none()


async def _get_user_by_id(session: AsyncSession, user_id: str) -> User | None:
    """按 user_id（UUID 字符串）查询 User 对象（admin session，不受 RLS 限制）。"""
    from uuid import UUID
    try:
        uid = UUID(user_id)
    except ValueError:
        return None
    result = await session.execute(
        select(User).where(User.id == uid)
    )
    return result.scalar_one_or_none()
