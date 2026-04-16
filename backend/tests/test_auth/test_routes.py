"""
认证路由集成测试

覆盖：
- POST /api/v1/auth/login 成功 / 密码错误 / 用户不存在
- POST /api/v1/auth/refresh 正常刷新 / 无效 token
- POST /api/v1/auth/logout 成功登出
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from tests.factories import TEST_PASSWORD, UserFactory


async def _insert_user(db_session: AsyncSession, **kwargs):
    """将 UserFactory 生成的用户插入数据库并刷新。"""
    user = UserFactory(**kwargs)
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, db_session: AsyncSession):
    """正确的用户名和密码应返回 200 及 token 对。"""
    user = await _insert_user(db_session, role="viewer")

    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": user.username, "password": TEST_PASSWORD},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 30 * 60


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, db_session: AsyncSession):
    """密码错误应返回 401。"""
    user = await _insert_user(db_session)

    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": user.username, "password": "wrong-password"},
    )

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    """用户不存在应返回 401（与密码错误相同的错误，防止枚举）。"""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": "user_that_does_not_exist", "password": "any-password"},
    )

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient, db_session: AsyncSession, mock_redis):
    """有效的 refresh_token 应返回新的 token 对。"""
    user = await _insert_user(db_session, role="admin")

    # 先登录拿到初始 token 对
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"username": user.username, "password": TEST_PASSWORD},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    old_refresh_token = login_data["refresh_token"]
    old_access_token = login_data["access_token"]

    # 用 refresh_token 换新 token 对
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh_token},
    )

    assert refresh_resp.status_code == 200
    refresh_data = refresh_resp.json()
    assert "access_token" in refresh_data
    assert "refresh_token" in refresh_data
    # 新旧 token 应不同
    assert refresh_data["access_token"] != old_access_token
    assert refresh_data["refresh_token"] != old_refresh_token


@pytest.mark.asyncio
async def test_refresh_invalid_token(client: AsyncClient):
    """无效的 refresh_token 应返回 401。"""
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "this-token-does-not-exist-in-redis"},
    )

    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_logout(client: AsyncClient, db_session: AsyncSession, mock_redis):
    """登出应返回 200，且 refresh_token 被吊销。"""
    user = await _insert_user(db_session)

    # 登录拿 token
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"username": user.username, "password": TEST_PASSWORD},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    access_token = login_data["access_token"]
    refresh_token = login_data["refresh_token"]

    # 登出
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert logout_resp.status_code == 200
    assert logout_resp.json()["message"] == "登出成功"

    # 登出后 refresh_token 应已失效
    from app.auth.jwt import is_refresh_token_valid
    assert await is_refresh_token_valid(refresh_token) is False


@pytest.mark.asyncio
async def test_logout_without_token(client: AsyncClient):
    """未携带 Bearer token 时登出应返回 403（HTTPBearer 未授权）。"""
    resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": "some-token"},
    )

    # HTTPBearer 在缺少凭证时返回 403
    assert resp.status_code == 403
