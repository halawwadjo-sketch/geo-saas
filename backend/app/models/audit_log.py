"""
审计日志模型 — 对应数据库 audit_logs 表

记录系统中的关键操作，包含操作者、操作类型、
目标对象和变更前后的值。
此表不含 client_id，不受 RLS 约束。
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class AuditLog(TimestampMixin, Base):
    """
    审计日志实体。

    字段：
    - user_id: 操作者 UUID（非外键，仅记录）
    - action: 操作类型
    - target_type: 目标对象类型
    - target_id: 目标对象 ID（可选）
    - old_value: 变更前的值 JSONB 对象（可选）
    - new_value: 变更后的值 JSONB 对象（可选）
    """

    __tablename__ = "audit_logs"

    # 操作者 UUID — 非外键，仅记录
    user_id: Mapped[UUID | None] = mapped_column(
        nullable=True,
    )

    # 操作类型
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 目标对象类型
    target_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 目标对象 ID — 可选
    target_id: Mapped[UUID | None] = mapped_column(
        nullable=True,
    )

    # 变更前的值 JSONB 对象 — 可选，默认为空对象
    old_value: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default=text("'{}'::jsonb"),
    )

    # 变更后的值 JSONB 对象 — 可选，默认为空对象
    new_value: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default=text("'{}'::jsonb"),
    )

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} action={self.action!r} target={self.target_type!r}>"
