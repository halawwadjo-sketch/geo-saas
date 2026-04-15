"""
数据库连接层 — 提供 AsyncEngine、AsyncSession 和双 session 工厂

- get_session(): FastAPI 依赖注入用，带 RLS 支持
- get_service_session(): Celery 任务用，手动传入 client_id 或使用 admin 模式
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from uuid import UUID, UUID as _UUID

from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings

# ─── 引擎初始化 ───────────────────────────────────────────────────────────────

# 异步数据库引擎 — 使用 asyncpg 驱动
engine = create_async_engine(
    settings.DATABASE_URL,
    # 连接池回收时间（秒），防止空闲连接失效
    pool_recycle=3600,
    # 开启 SQL 语句回显（仅开发环境有意义，生产环境可通过 LOG_LEVEL 控制）
    echo=settings.DEBUG,
)

# 异步 session 工厂 — 所有 session 共享同一引擎
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    # 提交后不自动过期对象属性，避免访问已关闭 session 时触发懒加载报错
    expire_on_commit=False,
)

# ─── FastAPI 依赖注入 session ──────────────────────────────────────────────────


async def get_session(
    client_id: UUID | None = None,
    is_admin: bool = False,
) -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI 依赖注入用 session 生成器。

    参数：
    - client_id: 当前请求的 Client UUID，用于设置 PostgreSQL RLS 变量
    - is_admin: 是否以管理员身份运行（绕过 RLS 隔离）

    注意：
    - RLS SQL 语句的执行在 Step 2b 迁移中正式启用 RLS 策略后生效
    - 此处接口已定义，供后续中间件和依赖覆盖使用
    """
    async with async_session_factory() as session:
        # SET LOCAL 作用域为当前事务，必须在显式事务内执行
        async with session.begin():
            # 设置 RLS 会话变量，供 PostgreSQL 行级安全策略使用
            if client_id is not None:
                # 强制通过 UUID 构造函数验证格式，非法值抛 ValueError
                # SET LOCAL 不支持参数绑定，UUID 格式校验是防注入的唯一防线
                safe_id = str(_UUID(str(client_id)))
                await session.execute(
                    sa_text(f"SET LOCAL app.current_client_id = '{safe_id}'")
                )
            if is_admin:
                await session.execute(
                    sa_text("SET LOCAL app.is_admin = 'true'")
                )
            yield session
        # session.begin() 上下文管理器退出时自动提交或回滚


# ─── Celery 任务 session（上下文管理器形式）─────────────────────────────────────


@asynccontextmanager
async def get_service_session(
    client_id: UUID | None = None,
) -> AsyncGenerator[AsyncSession, None]:
    """
    Celery 任务用 session 上下文管理器。

    参数：
    - client_id: 指定目标 Client UUID；传入 None 时以系统管理员模式运行

    使用示例：
        async with get_service_session(client_id=some_uuid) as session:
            result = await session.execute(...)

    行为：
    - 传入 client_id → 设置 RLS 变量 app.current_client_id（数据隔离模式）
    - client_id=None → 设置 app.is_admin = 'true'（系统级全局操作）
    - 任务结束后自动提交事务，异常时自动回滚
    """
    async with async_session_factory() as session:
        async with session.begin():
            if client_id is not None:
                # 强制通过 UUID 构造函数验证格式，非法值抛 ValueError
                # SET LOCAL 不支持参数绑定，UUID 格式校验是防注入的唯一防线
                safe_id = str(_UUID(str(client_id)))
                # 数据隔离模式：限定 RLS 作用域到指定 Client
                await session.execute(
                    sa_text(f"SET LOCAL app.current_client_id = '{safe_id}'")
                )
            else:
                # 系统管理员模式：绕过 RLS，用于跨租户系统级操作
                await session.execute(
                    sa_text("SET LOCAL app.is_admin = 'true'")
                )
            yield session
        # session.begin() 上下文管理器在退出时自动提交或回滚
