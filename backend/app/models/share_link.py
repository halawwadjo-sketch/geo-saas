"""
分享链接模型 — 对应数据库 share_links 表

存储报告分享链接的配置，包含令牌、权限、
密码保护和有效期等信息。
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class ShareLink(TimestampMixin, Base):
    """
    分享链接实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - token: 唯一分享令牌
    - permissions: 权限配置 JSONB 对象
    - password_hash: 访问密码哈希（可选）
    - expires_at: 过期时间（可选）
    - is_active: 是否启用
    """

    __tablename__ = "share_links"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 唯一分享令牌 — 唯一约束+索引
    token: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True,
    )

    # 权限配置 JSONB 对象 — 默认为空对象
    permissions: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 访问密码哈希 — 可选
    password_hash: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    # 过期时间 — 可选
    expires_at: Mapped[datetime | None] = mapped_column(
        nullable=True,
    )

    # 是否启用 — 默认启用
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<ShareLink id={self.id} token={self.token!r} active={self.is_active}>"
