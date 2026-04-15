"""
商家模型 — 对应数据库 merchants 表

存储线下商家的基本信息，是整个系统的核心实体。
一个商家可以成为一个或多个 Client（GEO SaaS 客户）的关联主体。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.merchant_relation import MerchantRelation


class Merchant(TimestampMixin, Base):
    """
    商家实体。

    字段：
    - name: 商家名称（必填）
    - category: 行业分类，如"餐饮"、"零售"
    - city: 所在城市
    - district: 所在区/县
    - address: 详细地址
    - phone: 联系电话
    - extra_info: 扩展信息 JSONB，存放无固定结构的附加数据
    """

    __tablename__ = "merchants"

    # 商家名称 — 必填，用于 AI 搜索内容优化
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)

    # 行业分类 — 可选，如 "餐饮" / "零售" / "教育"
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # 城市 — 可选
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # 区/县 — 可选
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # 详细地址 — 可选，支持长文本
    address: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 联系电话 — 可选
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # 扩展信息 JSONB — 存放无固定结构的附加数据，默认为空对象
    extra_info: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 反向引用：该商家下的所有 Client
    clients: Mapped[list["Client"]] = relationship(
        "Client",
        back_populates="merchant",
        cascade="all, delete-orphan",
    )

    # 反向引用：该商家作为 merchant_a 的所有关联记录
    relations_as_a: Mapped[list["MerchantRelation"]] = relationship(
        "MerchantRelation",
        foreign_keys="MerchantRelation.merchant_a_id",
        back_populates="merchant_a",
        cascade="all, delete-orphan",
    )

    # 反向引用：该商家作为 merchant_b 的所有关联记录
    relations_as_b: Mapped[list["MerchantRelation"]] = relationship(
        "MerchantRelation",
        foreign_keys="MerchantRelation.merchant_b_id",
        back_populates="merchant_b",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Merchant id={self.id} name={self.name!r}>"
