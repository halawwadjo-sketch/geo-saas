"""
评分模块测试专用 conftest

覆盖全局 conftest 中需要 Docker 的 fixture，
让评分测试无需 Docker/PostgreSQL 即可独立运行。
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture(scope="session")
def postgres_container():
    """覆盖：评分测试不需要真实 PostgreSQL 容器。"""
    yield None


@pytest_asyncio.fixture(scope="session")
async def test_engine(postgres_container):
    """覆盖：评分测试不需要真实数据库引擎。"""
    yield None


@pytest.fixture(scope="session", autouse=True)
def override_database(test_engine):
    """覆盖：评分测试不需要重定向数据库。"""
    yield


@pytest_asyncio.fixture
async def db_session():
    """提供可配置的 AsyncMock session，供各测试自行注入返回值。"""
    session = AsyncMock()
    # 默认 execute 返回空结果集，测试可覆盖
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_result.scalar_one_or_none.return_value = None
    session.execute.return_value = mock_result
    yield session
