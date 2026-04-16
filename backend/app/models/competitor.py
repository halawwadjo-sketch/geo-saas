"""
竞品模型 — 对应数据库 competitors 表

存储客户的竞争对手信息，支持 AI 自动发现和人工确认，
用于竞品分析和排名对比。
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class Competitor(TimestampMixin, Base):
    """
    竞品实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - competitor_name: 竞品名称
    - source_type: 发现来源（ai_mention/manual/auto_detect）
    - is_confirmed: 是否已人工确认
    """

    __tablename__ = "competitors"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 竞品名称
    competitor_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    # 发现来源类型
    source_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 是否已人工确认 — 默认未确认
    is_confirmed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<Competitor id={self.id} name={self.competitor_name!r}>"
