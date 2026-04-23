"""
系统配置模型 — 对应数据库 system_configs 表

存储可热更新的系统级配置（如 LLM 中转站配置），
通过 key 唯一索引，value 使用 JSONB 存储结构化配置。
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class SystemConfig(TimestampMixin, Base):
    """
    系统配置实体（全局共享，无 client_id）。

    字段：
    - key: 配置键名，全局唯一
    - value: 配置值 JSONB 对象
    - description: 配置说明（可选）
    """

    __tablename__ = "system_configs"

    # 配置键（全局唯一），例如 "llm"
    key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True,
    )

    # 配置值（JSONB，结构随 key 变化）
    value: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 配置说明
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"<SystemConfig key={self.key!r}>"
