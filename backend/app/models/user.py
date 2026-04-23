"""
用户模型 — 对应数据库 users 表

存储系统操作人员账户信息（管理员 / 查看者）。
client_ids 以 JSONB 数组形式存放该用户有权访问的 Client UUID 列表，
不使用外键约束，以便灵活支持多租户权限分配。
"""

from __future__ import annotations

import enum

from sqlalchemy import Boolean, Enum as SAEnum, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class UserRole(str, enum.Enum):
    """用户角色枚举。"""
    # 管理员：拥有全部操作权限
    admin = "admin"
    # 查看者：只读权限
    viewer = "viewer"


class User(TimestampMixin, Base):
    """
    系统用户实体。

    字段：
    - username: 登录用户名（全局唯一）
    - hashed_password: bcrypt 哈希后的密码，不存明文
    - role: 角色（admin / viewer）
    - client_ids: 该用户有权访问的 Client UUID 列表（JSONB 数组）
    """

    __tablename__ = "users"

    # 用户名 — 唯一，用于登录鉴别
    username: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True,
    )

    # 哈希密码 — 存储 bcrypt 结果，不存明文
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # 用户角色 — 使用 PostgreSQL 原生 ENUM 类型
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role_enum", create_type=False),
        nullable=False,
        default=UserRole.viewer,
        server_default=UserRole.viewer.value,
    )

    # 授权访问的 Client UUID 列表 — JSONB 数组，默认为空数组
    client_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role}>"
