"""
评分历史模型 — 对应数据库 score_history 表

存储客户在各搜索引擎上的 GEO 评分历史记录，
包含总分、各维度得分、置信度及平滑处理后的分数。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Float, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class ScoreHistory(TimestampMixin, Base):
    """
    评分历史实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - engine: 搜索引擎名称
    - total_score: 综合总分
    - dimension_scores: 各维度得分 JSONB 对象
    - confidence_levels: 各维度置信度 JSONB 对象
    - raw_score: 原始得分（可选）
    - smoothed_score: 平滑处理后的得分（可选）
    """

    __tablename__ = "score_history"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 搜索引擎名称
    engine: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 综合总分
    total_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # 各维度得分 JSONB 对象 — 默认为空对象
    dimension_scores: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 各维度置信度 JSONB 对象 — 默认为空对象
    confidence_levels: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 原始得分 — 可选
    raw_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 平滑处理后的得分 — 可选
    smoothed_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<ScoreHistory id={self.id} engine={self.engine!r} score={self.total_score}>"
