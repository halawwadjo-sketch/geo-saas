"""
客户模型 — 对应数据库 clients 表

Client 是 GEO SaaS 的直接付费客户（商家的运营团队），
与 Merchant（被优化的商家实体）一对一或一对多关联。

RLS（行级安全）的核心隔离单元：所有业务数据通过 client_id 分区。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Enum as SAEnum, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.keyword import Keyword
    from app.models.merchant import Merchant


class ClientMode(str, enum.Enum):
    """客户当前运营模式。"""
    # 进攻模式：主动抢占 AI 搜索排名
    attack = "attack"
    # 维持模式：保持现有排名
    maintain = "maintain"
    # 紧急模式：应对负面舆情
    emergency = "emergency"


class OnboardingStatus(str, enum.Enum):
    """客户入驻状态枚举。"""
    # 待完善信息
    pending = "pending"
    # 信息采集完成
    collected = "collected"
    # 关键词配置完成
    keywords_set = "keywords_set"
    # 全部完成，可正常使用
    completed = "completed"


class Client(TimestampMixin, Base):
    """
    GEO SaaS 客户实体。

    字段：
    - merchant_id: 关联商家的 UUID（外键 → merchants.id）
    - mode: 运营模式（attack / maintain / emergency）
    - config: 客户专属配置 JSONB，存放个性化优化参数
    - onboarding_status: 入驻进度状态
    """

    __tablename__ = "clients"

    # 关联商家 — 外键约束，不级联删除（商家删除前须先处理客户）
    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # 运营模式 — 使用 PostgreSQL 原生 ENUM 类型
    mode: Mapped[ClientMode] = mapped_column(
        SAEnum(ClientMode, name="client_mode_enum", create_type=False),
        nullable=False,
        default=ClientMode.maintain,
        server_default=ClientMode.maintain.value,
    )

    # 客户专属配置 JSONB — 存放个性化优化参数，默认为空对象
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 入驻状态 — 用于引导用户完成配置流程
    onboarding_status: Mapped[OnboardingStatus] = mapped_column(
        SAEnum(OnboardingStatus, name="onboarding_status_enum", create_type=False),
        nullable=False,
        default=OnboardingStatus.pending,
        server_default=OnboardingStatus.pending.value,
    )

    # 客户名称 — 可选，可与商家名不同（如品牌名）
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联商家实体
    merchant: Mapped["Merchant"] = relationship(
        "Merchant",
        back_populates="clients",
    )

    # 该客户下的所有关键词
    keywords: Mapped[list["Keyword"]] = relationship(
        "Keyword",
        back_populates="client",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Client id={self.id} merchant_id={self.merchant_id} mode={self.mode}>"
