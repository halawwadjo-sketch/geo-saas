"""
关键词模型 — 对应数据库 keywords 表

存储每个 Client 配置的 SEO/GEO 目标关键词。
支持意图分级（T1/T2/T3）、聚类归组和季节性标签，
用于驱动 AI 内容生成和排名追踪。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Enum as SAEnum, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class IntentTier(str, enum.Enum):
    """关键词意图层级枚举。"""
    # 高意图：直接购买/决策词
    T1 = "T1"
    # 中意图：调研/比较词
    T2 = "T2"
    # 低意图：泛流量/品牌认知词
    T3 = "T3"


class KeywordStatus(str, enum.Enum):
    """关键词状态枚举。"""
    # 活跃：参与内容生成和排名追踪
    active = "active"
    # 暂停：暂时停用，保留配置
    paused = "paused"
    # 归档：已停用，仅保留历史数据
    archived = "archived"


class Keyword(TimestampMixin, Base):
    """
    关键词实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - keyword: 关键词文本（必填）
    - intent_tier: 意图层级（T1 / T2 / T3）
    - cluster_id: 聚类标识，用于将相关关键词归组
    - seasonal_tags: 季节性标签 JSONB 数组，如 ["春节", "情人节"]
    - status: 关键词状态（active / paused / archived）
    """

    __tablename__ = "keywords"

    # 所属客户 — 外键约束，客户删除时级联删除关键词
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 关键词文本 — 必填
    keyword: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # 意图层级 — 使用 PostgreSQL 原生 ENUM 类型
    intent_tier: Mapped[IntentTier] = mapped_column(
        SAEnum(IntentTier, name="intent_tier_enum", create_type=False),
        nullable=False,
    )

    # 聚类标识 — 可选，用于将同主题关键词归组
    cluster_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # 季节性标签 JSONB 数组 — 存放适用的节日/季节标签，默认为空数组
    seasonal_tags: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    # 关键词状态 — 使用 PostgreSQL 原生 ENUM 类型
    status: Mapped[KeywordStatus] = mapped_column(
        SAEnum(KeywordStatus, name="keyword_status_enum", create_type=False),
        nullable=False,
        default=KeywordStatus.active,
        server_default=KeywordStatus.active.value,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship(
        "Client",
        back_populates="keywords",
    )

    def __repr__(self) -> str:
        return f"<Keyword id={self.id} keyword={self.keyword!r} tier={self.intent_tier}>"
