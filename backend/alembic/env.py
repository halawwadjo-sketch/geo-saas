"""
Alembic 迁移环境配置 — 异步模式

使用 asyncpg 异步驱动执行迁移，从 app.config.settings 读取数据库连接串，
从 app.models.base.Base 获取元数据用于 autogenerate。
"""

import asyncio
import sys
from logging.config import fileConfig
from pathlib import Path

# 确保项目根目录在 sys.path 中，使 `app.*` 包能被 import
# 这样在容器内或本地运行 `alembic upgrade head` 都能正确解析模块
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.config import settings
from app.models.base import Base

# 导入所有模型，确保 Base.metadata 包含全部表定义
import app.models  # noqa: F401

# Alembic 配置对象 — 提供对 alembic.ini 的访问
config = context.config

# 设置日志
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 目标元数据 — 用于 autogenerate 对比
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    离线模式执行迁移。

    仅生成 SQL 语句到标准输出，不连接数据库。
    适用于生成迁移脚本供 DBA 审查。
    """
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # 对比类型变更（如 String(100) → String(200)）
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """在已有连接上执行迁移。"""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """
    在线模式执行迁移（异步）。

    创建异步引擎，获取连接后执行迁移。
    使用 NullPool 避免迁移完成后残留连接。
    """
    # 将 DATABASE_URL 注入到 alembic 配置
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = settings.DATABASE_URL

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        # 迁移是一次性操作，使用 NullPool 避免连接泄漏
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """在线模式入口 — 委托给异步实现。"""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
