"""
JWT 操作模块 — Token 创建、解码、吊销

职责：
- create_access_token: 签发 HS256 JWT（30 分钟有效期）
- create_refresh_token: 生成随机 opaque token 并存入 Redis（7 天 TTL）
- decode_token: 验证并解码 JWT，返回 TokenPayload
- revoke_refresh_token: 从 Redis 删除 refresh token
- is_refresh_token_valid: 检查 refresh token 是否仍在 Redis 中有效
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import redis.asyncio as aioredis
from jose import JWTError, jwt

from app.config import settings
from app.schemas.auth import TokenPayload

# ─── Redis 单例 ────────────────────────────────────────────────────────────────
# 模块加载时创建，测试时通过 monkeypatch 替换为 fakeredis 实例
redis_client: aioredis.Redis = aioredis.Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
)

# ─── Redis Key 前缀 ────────────────────────────────────────────────────────────
_REFRESH_KEY_PREFIX = "refresh:"


def _refresh_key(token: str) -> str:
    """生成 refresh token 在 Redis 中的 key。"""
    return f"{_REFRESH_KEY_PREFIX}{token}"


# ─── Access Token ──────────────────────────────────────────────────────────────


def create_access_token(
    user_id: str,
    role: str,
    client_ids: list[str],
) -> str:
    """
    签发 HS256 JWT access token。

    参数：
    - user_id: 用户 UUID 字符串，写入 sub 字段
    - role: 用户角色（admin / viewer）
    - client_ids: 用户有权访问的 Client UUID 列表

    返回：
    - 签名后的 JWT 字符串，有效期 30 分钟
    """
    now = datetime.now(tz=timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": user_id,
        "role": role,
        "client_ids": client_ids,
        # exp 使用 Unix 时间戳（整数）
        "exp": int(expire.timestamp()),
        # 标记 token 类型，供 decode_token 区分
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


# ─── Refresh Token ─────────────────────────────────────────────────────────────


async def create_refresh_token(user_id: str) -> str:
    """
    生成随机 opaque refresh token 并写入 Redis。

    Token 使用 secrets.token_urlsafe(48) 生成，不包含用户数据，
    仅作为 Redis key 的后半段，在服务器端与 user_id 关联。

    参数：
    - user_id: 用户 UUID 字符串，作为 Redis value 存储

    返回：
    - URL 安全的随机 token 字符串
    """
    token = secrets.token_urlsafe(48)
    ttl_seconds = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    # key = "refresh:{token}"，value = user_id，TTL = 7 天
    await redis_client.set(_refresh_key(token), user_id, ex=ttl_seconds)
    return token


# ─── Token 解码 ────────────────────────────────────────────────────────────────


def decode_token(token: str) -> TokenPayload:
    """
    解码并验证 JWT token。

    验证内容：
    - 签名合法性
    - 过期时间（exp 字段）

    参数：
    - token: JWT 字符串

    返回：
    - TokenPayload 对象

    抛出：
    - JWTError（由调用方转换为 HTTP 401）
    """
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
    return TokenPayload(**payload)


# ─── Refresh Token 吊销 ────────────────────────────────────────────────────────


async def revoke_refresh_token(token: str) -> None:
    """
    吊销 refresh token — 从 Redis 删除对应的 key。

    参数：
    - token: 需要吊销的 refresh token 字符串
    """
    await redis_client.delete(_refresh_key(token))


# ─── Refresh Token 有效性检查 ──────────────────────────────────────────────────


async def is_refresh_token_valid(token: str) -> bool:
    """
    检查 refresh token 是否仍在 Redis 中有效。

    参数：
    - token: 待验证的 refresh token 字符串

    返回：
    - True 表示有效，False 表示已过期或已被吊销
    """
    result = await redis_client.exists(_refresh_key(token))
    return bool(result)


async def get_user_id_from_refresh_token(token: str) -> str | None:
    """
    从 Redis 获取 refresh token 对应的 user_id。

    参数：
    - token: refresh token 字符串

    返回：
    - user_id 字符串，或 None（token 不存在 / 已过期）
    """
    return await redis_client.get(_refresh_key(token))
