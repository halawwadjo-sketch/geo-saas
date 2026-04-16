"""
逆向模型 — 对应数据库 reverse_models 表

存储 AI 搜索引擎排名因子的逆向工程模型数据，
包含因子权重、SHAP 值、置信度等信息。
此表为全局模型，不含 client_id，不受 RLS 约束。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Float, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class ReverseModel(TimestampMixin, Base):
    """
    逆向工程模型实体。

    字段：
    - engine: 搜索引擎名称
    - model_type: 模型类型
    - factors: 排名因子 JSONB 对象
    - shap_values: SHAP 解释值 JSONB 对象
    - confidence: 模型置信度（可选）
    - sample_size: 训练样本数量（可选）
    """

    __tablename__ = "reverse_models"

    # 搜索引擎名称
    engine: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 模型类型
    model_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 排名因子 JSONB 对象 — 默认为空对象
    factors: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # SHAP 解释值 JSONB 对象 — 默认为空对象
    shap_values: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 模型置信度 — 可选
    confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 训练样本数量 — 可选
    sample_size: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"<ReverseModel id={self.id} engine={self.engine!r} type={self.model_type!r}>"
