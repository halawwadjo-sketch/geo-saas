"""
JWT 单元测试

覆盖：
- create_access_token + decode_token 正常流程
- 过期 token 解码抛出异常
- refresh token Redis 生命周期（创建 → 验证 → 吊销）
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from jose import JWTError, jwt

from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    is_refresh_token_valid,
    revoke_refresh_token,
)
from app.config import settings
from app.schemas.auth import TokenPayload


@pytest.mark.asyncio
async def test_create_and_decode_access_token():
    """access_token 正常创建 + 解码，字段值匹配。"""
    token = create_access_token("user-123", "admin", ["client-1", "client-2"])
    payload = decode_token(token)

    assert payload.sub == "user-123"
    assert payload.role == "admin"
    assert payload.client_ids == ["client-1", "client-2"]
    assert payload.type == "access"
    # exp 应为约 30 分钟后
    now_ts = int(datetime.now(tz=timezone.utc).timestamp())
    assert payload.exp > now_ts
    assert payload.exp <= now_ts + 31 * 60  # 最多 31 分钟（留 1 分钟误差）


@pytest.mark.asyncio
async def test_access_token_contains_correct_type():
    """确保 type 字段为 'access'（区别于 refresh）。"""
    token = create_access_token("user-456", "viewer", [])
    payload = decode_token(token)
    assert payload.type == "access"


@pytest.mark.asyncio
async def test_decode_expired_token():
    """已过期的 token 解码时应抛出 JWTError。"""
    # 手动构造一个已过期的 token（exp = 过去 1 秒）
    expired_exp = int((datetime.now(tz=timezone.utc) - timedelta(seconds=1)).timestamp())
    payload = {
        "sub": "user-expired",
        "role": "viewer",
        "client_ids": [],
        "exp": expired_exp,
        "type": "access",
    }
    expired_token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    with pytest.raises(JWTError):
        decode_token(expired_token)


@pytest.mark.asyncio
async def test_decode_invalid_signature():
    """签名错误的 token 解码时应抛出 JWTError。"""
    # 用正确 secret 生成 token，然后用错误 secret 解码 → 签名验证失败
    token = create_access_token("user-789", "viewer", [])

    from jose import jwt as jose_jwt
    with pytest.raises(JWTError):
        jose_jwt.decode(token, "wrong-secret-key", algorithms=[settings.JWT_ALGORITHM])


@pytest.mark.asyncio
async def test_refresh_token_redis_lifecycle(mock_redis):
    """refresh token 完整 Redis 生命周期：创建 → 验证有效 → 吊销 → 验证无效。"""
    token = await create_refresh_token("user-123")

    # 创建后应在 Redis 中存在
    assert await is_refresh_token_valid(token) is True

    # 吊销后应从 Redis 删除
    await revoke_refresh_token(token)
    assert await is_refresh_token_valid(token) is False


@pytest.mark.asyncio
async def test_refresh_token_is_unique(mock_redis):
    """两次调用 create_refresh_token 应生成不同的 token。"""
    token1 = await create_refresh_token("user-123")
    token2 = await create_refresh_token("user-123")
    assert token1 != token2


@pytest.mark.asyncio
async def test_revoke_nonexistent_token_is_safe(mock_redis):
    """吊销不存在的 token 不应抛出异常（幂等操作）。"""
    # 不应抛出任何异常
    await revoke_refresh_token("nonexistent-token-that-does-not-exist")


@pytest.mark.asyncio
async def test_is_refresh_token_valid_for_nonexistent(mock_redis):
    """查询不存在的 token 应返回 False。"""
    result = await is_refresh_token_valid("totally-fake-token")
    assert result is False
