"""
ORM 基类模块 — 所有数据模型的共同基础

提供：
- Base: SQLAlchemy DeclarativeBase，所有模型继承此类
- TimestampMixin: 自动管理 id / created_at / updated_at 三个公共字段
  - id 使用 PostgreSQL 16 的 gen_random_uuid() 在数据库层生成
  - updated_at 不使用 ORM onupdate，依赖 Step 2b 创建的 PostgreSQL 触发器
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """所有 ORM 模型的声明基类。"""
    pass


class TimestampMixin:
    """
    公共时间戳字段 Mixin，被所有业务模型继承。

    字段说明：
    - id: UUID 主键，由 PostgreSQL gen_random_uuid() 生成（server_default），不依赖 Python 层
    - created_at: 行创建时间，由数据库 now() 填充
    - updated_at: 行最后修改时间，初始值由数据库 now() 填充，
                  后续更新由 Step 2b 迁移脚本中的 PG 触发器维护，
                  此处不设置 ORM 层 onupdate 以避免双重更新冲突
    """

    # UUID 主键 — server_default 确保由数据库生成，Python 侧不传值
    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )

    # 创建时间 — 插入时由数据库 now() 填充
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )

    # 修改时间 — 插入时由数据库 now() 填充，后续由 PG 触发器维护
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
        # 注意：故意不设置 onupdate，触发器负责维护此字段
    )
