"""
费用追踪模型 — 对应数据库 cost_tracking 表

记录客户使用各项服务的费用信息，
包含费用类型、用量和估算成本。
注意：client_id 仅为 UUID 记录字段，非外键。
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Float, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class CostTracking(TimestampMixin, Base):
    """
    费用追踪实体。

    字段：
    - client_id: 客户 UUID（非外键，仅记录，带索引）
    - cost_type: 费用类型
    - quantity: 用量（默认 0）
    - estimated_cost: 估算成本（默认 0.0）
    """

    __tablename__ = "cost_tracking"

    # 客户 UUID — 非外键，仅记录，带索引
    client_id: Mapped[UUID] = mapped_column(
        nullable=False,
        index=True,
    )

    # 费用类型
    cost_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 用量 — 默认 0
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    # 估算成本 — 默认 0.0
    estimated_cost: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )

    def __repr__(self) -> str:
        return f"<CostTracking id={self.id} type={self.cost_type!r} cost={self.estimated_cost}>"
