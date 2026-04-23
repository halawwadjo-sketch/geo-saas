"""
002 新增 system_configs 表 — 可热更新的系统级配置

Revision ID: 002
Revises: 001
Create Date: 2026-04-18

包含：
- system_configs 表（key/value/description + timestamps）
- updated_at 触发器
- 默认 LLM 配置行（base_url 用 OpenAI 官方，api_key 留空等管理员填）
- 无 RLS（全局共享配置）
"""
from __future__ import annotations

import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEFAULT_LLM_CONFIG = {
    "base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "gpt-4o-mini",
    "max_tokens": 2000,
    "temperature": 0.7,
    "enabled": False,
}


def upgrade() -> None:
    """创建 system_configs 表 + 触发器 + 插入默认 LLM 配置。"""
    # 1. 建表
    op.create_table(
        "system_configs",
        sa.Column(
            "id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column(
            "value",
            JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # 2. 建索引
    op.create_index(
        "ix_system_configs_key",
        "system_configs",
        ["key"],
        unique=True,
    )

    # 3. 绑定 updated_at 触发器（函数已在 001 创建）
    op.execute(
        """
        CREATE TRIGGER trg_system_configs_set_updated_at
        BEFORE UPDATE ON system_configs
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )

    # 4. 插入默认 LLM 配置行（等管理员通过 UI 填写 api_key）
    op.execute(
        sa.text(
            """
            INSERT INTO system_configs (key, value, description)
            VALUES (:key, CAST(:value AS JSONB), :description)
            """
        ).bindparams(
            key="llm",
            value=json.dumps(DEFAULT_LLM_CONFIG),
            description="LLM 中转站配置（OpenAI 兼容协议）。admin 可在 UI 热更新。",
        )
    )


def downgrade() -> None:
    """回滚：删表 + 触发器。"""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_system_configs_set_updated_at ON system_configs;"
    )
    op.drop_index("ix_system_configs_key", table_name="system_configs")
    op.drop_table("system_configs")
