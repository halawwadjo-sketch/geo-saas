"""
内容引用模型 — 对应数据库 content_citations 表

追踪生成内容在搜索引擎中被引用的情况，
记录首次和最近一次被引用的时间。
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.generated_content import GeneratedContent


class ContentCitation(TimestampMixin, Base):
    """
    内容引用实体。

    字段：
    - content_id: 关联生成内容 UUID（外键 → generated_contents.id）
    - engine: 搜索引擎名称
    - query: 搜索查询词
    - cited_source_text: 引用来源文本（可选）
    - first_seen_at: 首次发现时间
    - last_seen_at: 最近发现时间
    """

    __tablename__ = "content_citations"

    # 关联生成内容 — 外键约束，内容删除时级联删除
    content_id: Mapped[UUID] = mapped_column(
        ForeignKey("generated_contents.id", ondelete="CASCADE"),
        nullable=False,
    )

    # 搜索引擎名称
    engine: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 搜索查询词
    query: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # 引用来源文本 — 可选
    cited_source_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # 首次发现时间 — 由数据库 now() 填充
    first_seen_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )

    # 最近发现时间 — 由数据库 now() 填充
    last_seen_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联生成内容
    content: Mapped["GeneratedContent"] = relationship("GeneratedContent")

    def __repr__(self) -> str:
        return f"<ContentCitation id={self.id} engine={self.engine!r}>"
