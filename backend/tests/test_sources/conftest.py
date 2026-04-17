"""
来源分析测试配置

覆盖全局 conftest 中需要 Docker 的 fixture，
让来源分析测试无需 Docker/PostgreSQL 即可独立运行。
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from unittest.mock import AsyncMock, MagicMock

from app.main import app


@pytest.fixture(scope="session")
def postgres_container():
    """覆盖：来源测试不需要真实 PostgreSQL 容器。"""
    yield None


@pytest_asyncio.fixture(scope="session")
async def test_engine(postgres_container):
    """覆盖：来源测试不需要真实数据库引擎。"""
    yield None


@pytest.fixture(scope="session", autouse=True)
def override_database(test_engine):
    """覆盖：来源测试不需要重定向数据库。"""
    yield


@pytest_asyncio.fixture
async def db_session(test_engine):
    """覆盖：返回 mock session，来源测试不需要真实 DB。"""
    yield MagicMock()


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    """异步 HTTP 测试客户端，通过 ASGITransport 直接调用 FastAPI app。"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
