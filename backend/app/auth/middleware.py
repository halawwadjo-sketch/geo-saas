"""
FastAPI 认证依赖 — 从 Authorization Bearer token 提取当前用户

提供：
- get_current_user: 依赖注入函数，解码 JWT 并返回 TokenPayload
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from app.auth.jwt import decode_token
from app.schemas.auth import TokenPayload

# HTTPBearer 安全方案，自动从请求头 Authorization: Bearer <token> 提取凭据
_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> TokenPayload:
    """
    FastAPI 依赖：从 Authorization: Bearer <token> 解码当前用户信息。

    验证步骤：
    1. HTTPBearer 自动提取 Bearer token（缺少或格式错误时返回 403）
    2. 调用 decode_token 验证签名和过期时间
    3. 解码失败时抛出 HTTP 401

    返回：
    - TokenPayload 对象（包含 sub、role、client_ids 等字段）

    抛出：
    - HTTPException(401): token 无效或已过期
    """
    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="token 无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload
