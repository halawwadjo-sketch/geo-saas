"""
Pytest 全局测试配置

提供以下 fixture：
- postgres_container: session 级别的 PostgreSQL 测试容器
- test_engine: session 级别的异步 SQLAlchemy 引擎（执行 alembic 迁移）
- override_database: session 级别，将 app.database.async_session_factory 重定向到测试容器
- db_session: 每个测试独立 session，测试后自动回滚
- mock_redis: 用 fakeredis 替换真实 Redis，每个测试自动生效（autouse）
- client: httpx AsyncClient，通过 ASGITransport 直接调用 FastAPI app
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from testcontainers.postgres import PostgresContainer

import fakeredis.aioredis
from app.main import app

# ─── 数据库 fixture ────────────────────────────────────────────────────────────


@pytest.fixture(scope="session")
def postgres_container():
    """
    session 级别：每次测试运行启动一个 PostgreSQL 16 容器。
    测试全程共享同一个容器，节省启动时间。
    """
    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg


@pytest_asyncio.fixture(scope="session")
async def test_engine(postgres_container):
    """
    session 级别：创建异步 SQLAlchemy 引擎并执行 alembic upgrade head。
    引擎在整个测试会话期间共享。
    """
    # testcontainers 默认返回 psycopg2 URL，替换为 asyncpg
    url = postgres_container.get_connection_url().replace("psycopg2", "asyncpg")
    engine = create_async_engine(url, echo=False)

    # 执行数据库迁移，确保 schema 与生产代码一致
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(alembic_cfg, "head")

    yield engine
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def override_database(test_engine):
    """
    session 级别，自动生效：将 app.database.async_session_factory 重定向到测试容器 DB。

    这是关键修复：login/refresh 等路由通过 get_service_session() 使用 async_session_factory，
    若不重定向则会连接生产数据库（settings.DATABASE_URL），导致路由测试找不到 db_session
    中插入的测试用户。
    """
    import app.database as db_module

    original_factory = db_module.async_session_factory
    # 用测试引擎创建新的 session factory，替换应用的全局 factory
    test_session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    db_module.async_session_factory = test_session_factory
    yield
    # 测试结束后恢复原始 factory
    db_module.async_session_factory = original_factory


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncSession:
    """
    每个测试独立 session，测试结束后自动回滚，保证测试间数据隔离。

    注意：不使用 session.begin() 作为 CM（那样退出时会尝试 commit），
    而是让 session 自动开始事务（autobegin=True），测试结束后手动 rollback。
    """
    session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session
        # 测试结束后回滚，不污染数据库状态
        await session.rollback()


# ─── Redis mock fixture ────────────────────────────────────────────────────────


@pytest_asyncio.fixture(autouse=True)
async def mock_redis(monkeypatch):
    """
    自动生效：用 fakeredis 替换真实 Redis 单例，保证每个测试的 Redis 状态隔离。

    monkeypatch 作用于 app.auth.jwt 模块中的 redis_client 变量。
    """
    fake = fakeredis.aioredis.FakeRedis()
    monkeypatch.setattr("app.auth.jwt.redis_client", fake)
    yield fake
    await fake.aclose()


# ─── HTTP 客户端 fixture ───────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def client() -> AsyncClient:
    """
    异步 HTTP 测试客户端，通过 ASGITransport 直接调用 FastAPI app，无需启动服务器。
    """
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
