"""
事件模型 — 对应数据库 events 表

存储系统事件队列，用于异步事件处理和任务调度。
支持事件类型+状态的复合索引优化查询。
此表不含 client_id，不受 RLS 约束。
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import Enum as SAEnum, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class EventStatus(str, enum.Enum):
    """事件处理状态枚举。"""
    # 待处理
    pending = "pending"
    # 已处理
    processed = "processed"
    # 处理失败
    failed = "failed"


class Event(TimestampMixin, Base):
    """
    事件实体。

    字段：
    - event_type: 事件类型（带索引）
    - payload: 事件负载 JSONB 对象
    - status: 处理状态（pending/processed/failed）
    - processed_at: 处理完成时间（可选）
    """

    __tablename__ = "events"

    # 复合索引：event_type + status，优化事件查询
    __table_args__ = (
        Index("ix_events_type_status", "event_type", "status"),
    )

    # 事件类型 — 带索引
    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    # 事件负载 JSONB 对象 — 默认为空对象
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 处理状态 — 默认为 pending
    status: Mapped[EventStatus] = mapped_column(
        SAEnum(EventStatus, name="event_status_enum", create_type=False),
        nullable=False,
        default=EventStatus.pending,
        server_default=EventStatus.pending.value,
    )

    # 处理完成时间 — 可选
    processed_at: Mapped[datetime | None] = mapped_column(
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"<Event id={self.id} type={self.event_type!r} status={self.status}>"
