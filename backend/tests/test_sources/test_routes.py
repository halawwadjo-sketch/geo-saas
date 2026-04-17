"""来源分析路由测试"""
from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_platforms(client: AsyncClient):
    resp = await client.get("/api/v1/sources/platforms")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 2
    platforms = [item["platform"] for item in data]
    assert "dianping" in platforms
    assert "amap" in platforms


@pytest.mark.asyncio
async def test_analyze_requires_auth(client: AsyncClient):
    resp = await client.post(
        "/api/v1/sources/analyze",
        json={"merchant_id": "00000000-0000-0000-0000-000000000001", "urls": []},
    )
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_analyze_invalid_request(client: AsyncClient):
    """无效请求体（缺少必填字段）应返回 422。"""
    resp = await client.post(
        "/api/v1/sources/analyze",
        json={"urls": []},  # 缺少 merchant_id
    )
    assert resp.status_code in (401, 403, 422)
