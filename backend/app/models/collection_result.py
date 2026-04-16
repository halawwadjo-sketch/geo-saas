"""
采集结果模型 — 对应数据库 collection_results 表

存储 AI 搜索引擎采集的原始结果数据，
包含原始文本、提及列表、引用来源等信息，
用于后续分析和评分。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.keyword import Keyword


class CollectionResult(TimestampMixin, Base):
    """
    采集结果实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - keyword_id: 关联关键词 UUID（外键 → keywords.id）
    - engine: 搜索引擎名称（如 chatgpt/perplexity/gemini）
    - raw_text: 原始采集文本
    - mentions: 提及列表 JSONB 数组
    - cited_sources: 引用来源 JSONB 数组
    - dom_fingerprint: DOM 指纹，用于去重
    - quality_check_passed: 质量检查是否通过
    - location: 地理位置信息 JSONB 对象
    """

    __tablename__ = "collection_results"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 关联关键词 — 外键约束，关键词删除时级联删除
    keyword_id: Mapped[UUID] = mapped_column(
        ForeignKey("keywords.id", ondelete="CASCADE"),
        nullable=False,
    )

    # 搜索引擎名称
    engine: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 原始采集文本
    raw_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # 提及列表 JSONB 数组 — 默认为空数组
    mentions: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    # 引用来源 JSONB 数组 — 默认为空数组
    cited_sources: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    # DOM 指纹 — 可选，用于去重检测
    dom_fingerprint: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    # 质量检查是否通过 — 默认未通过
    quality_check_passed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    # 地理位置信息 JSONB 对象 — 默认为空对象
    location: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    # 关联关键词
    keyword: Mapped["Keyword"] = relationship("Keyword")

    def __repr__(self) -> str:
        return f"<CollectionResult id={self.id} engine={self.engine!r}>"
