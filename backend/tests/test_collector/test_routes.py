"""
采集器 API 路由测试

覆盖 4 个端点的认证和基本功能：
- test_trigger_requires_auth — 未认证时返回 401/403
- test_get_health — 公开端点返回 200 + 健康状态
- test_get_status_requires_auth — 未认证时返回 401/403
- test_get_results_requires_auth — 未认证时返回 401/403
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_trigger_requires_auth(client: AsyncClient) -> None:
    """未认证时触发采集应返回 401 或 403。"""
    response = await client.post(
        "/api/v1/collection/trigger",
        json={
            "client_id": "00000000-0000-0000-0000-000000000001",
            "engines": ["doubao", "tongyi"],
        },
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_get_health(client: AsyncClient) -> None:
    """健康检查端点为公开端点，应返回 200。"""
    now = datetime.now(timezone.utc)
    mock_health = AsyncMock(
        return_value={
            "doubao": "healthy",
            "tongyi": "healthy",
            "last_check": now.isoformat(),
        }
    )

    # mock 掉真实的健康检查（避免实际调用 Playwright/API）
    with patch(
        "app.modules.collector.service.CollectorService.get_health",
        new_callable=AsyncMock,
    ) as mock_get_health:
        from app.schemas.collector import HealthResponse

        mock_get_health.return_value = HealthResponse(
            doubao="healthy",
            tongyi="healthy",
            last_check=now,
        )
        response = await client.get("/api/v1/collection/health")

    assert response.status_code == 200
    data = response.json()
    assert "doubao" in data
    assert "tongyi" in data
    assert data["doubao"] in ("healthy", "degraded", "offline")
    assert data["tongyi"] in ("healthy", "degraded", "offline")


@pytest.mark.asyncio
async def test_get_status_requires_auth(client: AsyncClient) -> None:
    """未认证时查询状态应返回 401 或 403。"""
    response = await client.get(
        "/api/v1/collection/status",
        params={"client_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_get_results_requires_auth(client: AsyncClient) -> None:
    """未认证时获取结果应返回 401 或 403。"""
    response = await client.get(
        "/api/v1/collection/results/00000000-0000-0000-0000-000000000001"
    )
    assert response.status_code in (401, 403)
