"""
报告快照模型 — 对应数据库 report_snapshots 表

存储客户报告的时间点快照数据，
用于历史对比和变化追踪。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class ReportSnapshot(TimestampMixin, Base):
    """
    报告快照实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - label: 快照标签
    - snapshot_data: 快照数据 JSONB 对象
    """

    __tablename__ = "report_snapshots"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 快照标签
    label: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    # 快照数据 JSONB 对象 — 默认为空对象
    snapshot_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<ReportSnapshot id={self.id} label={self.label!r}>"
