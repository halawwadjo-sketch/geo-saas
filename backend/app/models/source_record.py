"""
来源记录模型 — 对应数据库 source_records 表

存储商家在各平台（百度地图、大众点评、百度百科等）的
字段级信息记录，用于一致性检查和数据同步。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.merchant import Merchant


class ConsistencyStatus(str, enum.Enum):
    """数据一致性状态枚举。"""
    # 一致：各平台信息完全匹配
    consistent = "consistent"
    # 轻微差异：存在细微不同但不影响判断
    minor_diff = "minor_diff"
    # 错误：信息明显不一致
    wrong = "wrong"
    # 缺失：目标平台缺少此字段
    missing = "missing"


class SourceRecord(TimestampMixin, Base):
    """
    来源记录实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - merchant_id: 关联商家 UUID（外键 → merchants.id）
    - platform: 来源平台名称（如 baidu_map/dianping/baidu_baike）
    - field_name: 字段名称
    - field_value: 字段值（可选）
    - consistency_status: 数据一致性状态
    """

    __tablename__ = "source_records"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 关联商家 — 外键约束，商家删除时级联删除
    merchant_id: Mapped[UUID] = mapped_column(
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # 来源平台名称
    platform: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 字段名称
    field_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 字段值 — 可选
    field_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # 数据一致性状态 — 使用 PostgreSQL 原生 ENUM 类型
    consistency_status: Mapped[ConsistencyStatus] = mapped_column(
        SAEnum(ConsistencyStatus, name="consistency_status_enum", create_type=False),
        nullable=False,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    # 关联商家
    merchant: Mapped["Merchant"] = relationship("Merchant")

    def __repr__(self) -> str:
        return f"<SourceRecord id={self.id} platform={self.platform!r} field={self.field_name!r}>"
