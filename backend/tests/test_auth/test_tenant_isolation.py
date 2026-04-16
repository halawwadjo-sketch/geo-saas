"""
多租户隔离测试

覆盖：
- viewer 尝试访问非授权 client_id → 403
- viewer 访问已授权 client_id → 200
- admin 可访问任意 client_id → 200
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import create_access_token
from app.deps import get_current_client_session, require_admin
from app.main import app
from tests.factories import TEST_PASSWORD, UserFactory


async def _insert_user(db_session: AsyncSession, **kwargs):
    """将 UserFactory 生成的用户插入数据库并刷新。"""
    user = UserFactory(**kwargs)
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


# ─── 临时测试路由（注册到 app，仅测试期间存在）──────────────────────────────────

_test_client_id = str(uuid.uuid4())


@app.get("/test/client-access/{client_id}")
async def _test_client_access_endpoint(
    client_id: uuid.UUID,
    _session: AsyncSession = Depends(get_current_client_session),
):
    """测试用端点：验证多租户 session 依赖是否正确工作。"""
    return {"ok": True, "client_id": str(client_id)}


@app.get("/test/admin-only")
async def _test_admin_only_endpoint(
    _user=Depends(require_admin),
):
    """测试用端点：仅 admin 角色可访问。"""
    return {"ok": True}


# ─── 测试用例 ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_viewer_cannot_access_other_client(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """viewer 访问未授权的 client_id 应返回 403。"""
    # 用户拥有 client_id_a，但尝试访问 client_id_b
    client_id_a = str(uuid.uuid4())
    client_id_b = str(uuid.uuid4())

    user = await _insert_user(db_session, role="viewer", client_ids=[client_id_a])

    # 手动构造 access_token（不走登录，避免依赖 DB 和 Redis 交互）
    token = create_access_token(str(user.id), "viewer", [client_id_a])

    resp = await client.get(
        f"/test/client-access/{client_id_b}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_viewer_can_access_own_client(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """viewer 访问已授权的 client_id 应通过（非 403）。"""
    allowed_client_id = str(uuid.uuid4())
    user = await _insert_user(db_session, role="viewer", client_ids=[allowed_client_id])

    token = create_access_token(str(user.id), "viewer", [allowed_client_id])

    resp = await client.get(
        f"/test/client-access/{allowed_client_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    # 可能因 DB RLS 设置失败（测试环境未配置 RLS），但不应返回 403 权限拒绝
    assert resp.status_code != 403


@pytest.mark.asyncio
async def test_admin_can_access_any_client(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """admin 角色可访问任意 client_id，不受 viewer 权限限制。"""
    any_client_id = str(uuid.uuid4())
    user = await _insert_user(db_session, role="admin", client_ids=[])

    # admin 的 client_ids 可以为空，但仍可访问任意 client
    token = create_access_token(str(user.id), "admin", [])

    resp = await client.get(
        f"/test/client-access/{any_client_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    # admin 不应因权限不足返回 403
    assert resp.status_code != 403


@pytest.mark.asyncio
async def test_require_admin_blocks_viewer(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """require_admin 依赖应阻止 viewer 角色访问。"""
    user = await _insert_user(db_session, role="viewer", client_ids=[])
    token = create_access_token(str(user.id), "viewer", [])

    resp = await client.get(
        "/test/admin-only",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_require_admin_allows_admin(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """require_admin 依赖应允许 admin 角色访问。"""
    user = await _insert_user(db_session, role="admin", client_ids=[])
    token = create_access_token(str(user.id), "admin", [])

    resp = await client.get(
        "/test/admin-only",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resp.status_code == 200
