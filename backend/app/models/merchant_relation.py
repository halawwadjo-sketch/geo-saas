"""
商家关联模型 — 对应数据库 merchant_relations 表

描述两个商家之间的关系类型（竞争对手 / 同品类 / 同区域）。
用于 GEO 内容优化时分析竞争格局。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Enum as SAEnum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.merchant import Merchant


class RelationType(str, enum.Enum):
    """商家间关系类型枚举。"""
    # 直接竞争对手（同品类 + 同区域 + 正面竞争）
    competitor = "competitor"
    # 同品类但不直接竞争
    category = "category"
    # 同区域但不同品类
    area = "area"


class MerchantRelation(TimestampMixin, Base):
    """
    商家关联实体。

    merchant_a 与 merchant_b 之间的有向关系，relation_type 描述关系类型。
    约定：merchant_a_id < merchant_b_id（按 UUID 字典序），避免重复记录。
    此约束由应用层或数据库 CHECK 约束在 Step 2b 中实现。

    字段：
    - merchant_a_id: 关联商家 A 的 UUID（外键 → merchants.id）
    - merchant_b_id: 关联商家 B 的 UUID（外键 → merchants.id）
    - relation_type: 关系类型（competitor / category / area）
    """

    __tablename__ = "merchant_relations"

    # 联合唯一约束：防止 (merchant_a, merchant_b, relation_type) 重复记录
    __table_args__ = (
        UniqueConstraint(
            "merchant_a_id",
            "merchant_b_id",
            "relation_type",
            name="uq_merchant_relation",
        ),
    )

    # 商家 A — 外键约束，CASCADE 删除商家时清理关联
    merchant_a_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 商家 B — 外键约束
    merchant_b_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 关系类型 — 使用 PostgreSQL 原生 ENUM 类型
    relation_type: Mapped[RelationType] = mapped_column(
        SAEnum(RelationType, name="relation_type_enum", create_type=False),
        nullable=False,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 商家 A 实体
    merchant_a: Mapped["Merchant"] = relationship(
        "Merchant",
        foreign_keys=[merchant_a_id],
        back_populates="relations_as_a",
    )

    # 商家 B 实体
    merchant_b: Mapped["Merchant"] = relationship(
        "Merchant",
        foreign_keys=[merchant_b_id],
        back_populates="relations_as_b",
    )

    def __repr__(self) -> str:
        return (
            f"<MerchantRelation id={self.id} "
            f"a={self.merchant_a_id} b={self.merchant_b_id} "
            f"type={self.relation_type}>"
        )
