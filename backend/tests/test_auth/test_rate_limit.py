"""
限流测试

覆盖：
- 登录端点在超过 5 次/分钟后返回 429
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_login_rate_limit(client: AsyncClient):
    """
    连续向登录端点发送 6 次请求：
    - 前 5 次：正常处理（401 或 200，取决于凭据）
    - 第 6 次：应返回 429 Too Many Requests
    """
    login_payload = {"username": "rate_limit_test_user", "password": "any-password"}

    # 发送前 5 次请求（凭据无效，但限流还未触发）
    for i in range(5):
        resp = await client.post("/api/v1/auth/login", json=login_payload)
        # 前 5 次应返回 401（凭据错误）或 200（凭据正确）
        assert resp.status_code in (200, 401), (
            f"第 {i + 1} 次请求期望 200/401，实际为 {resp.status_code}"
        )

    # 第 6 次应触发限流
    resp = await client.post("/api/v1/auth/login", json=login_payload)
    assert resp.status_code == 429, (
        f"第 6 次请求期望 429，实际为 {resp.status_code}"
    )
