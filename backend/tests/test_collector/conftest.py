"""
采集器测试专用 conftest

为无 Docker 环境提供必要的 fixture 覆盖。
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch

# 覆盖 session 级别的 postgres_container fixture（避免依赖 Docker）
@pytest.fixture(scope="session")
def postgres_container():
    """Mock PostgresContainer — 无需 Docker。"""
    mock = MagicMock()
    mock.get_connection_url.return_value = "postgresql+asyncpg://test:test@localhost:5432/test"
    yield mock


@pytest.fixture(scope="session")
def test_engine(postgres_container):
    """Mock 测试引擎 — 无需真实数据库连接。"""
    mock = MagicMock()
    yield mock


@pytest.fixture(scope="session", autouse=True)
def override_database(test_engine):
    """Mock 数据库覆盖 — 无需真实数据库。"""
    yield


@pytest_asyncio.fixture
async def db_session():
    """Mock 数据库 session。"""
    session = AsyncMock()
    yield session


@pytest_asyncio.fixture
async def client():
    """异步 HTTP 测试客户端。"""
    from httpx import ASGITransport, AsyncClient
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
