"""
001 初始 schema — 20 张表 + 索引 + updated_at 触发器 + RLS 策略

Revision ID: 001
Revises: None
Create Date: 2026-04-16

本迁移脚本手写（非 autogenerate），确保完全控制：
- 20 张业务表 CREATE TABLE（与 ORM 模型严格对齐）
- 关键字段索引（client_id, engine, keyword_id, created_at 等）
- set_updated_at() 触发器函数 + 20 张表的 BEFORE UPDATE 触发器
- 含 client_id 的 12 张业务表启用 RLS + 租户隔离策略
- clients 表使用 id 字段做 RLS 隔离
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

# revision identifiers
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ─── 所有 20 张表名（按外键依赖顺序）─────────────────────────────────────────
ALL_TABLES = [
    "merchants",
    "merchant_relations",
    "clients",
    "users",
    "keywords",
    "collection_results",
    "source_records",
    "reverse_models",
    "competitors",
    "score_history",
    "diagnostic_issues",
    "optimization_tasks",
    "generated_contents",
    "content_citations",
    "share_links",
    "report_snapshots",
    "report_access_logs",
    "audit_logs",
    "events",
    "cost_tracking",
]

# 含 client_id 外键列的表（需要 RLS 租户隔离）
# 注意：content_citations 无直接 client_id，通过 generated_contents CASCADE 间接保护
RLS_TABLES_WITH_CLIENT_ID = [
    "keywords",
    "collection_results",
    "source_records",
    "competitors",
    "score_history",
    "diagnostic_issues",
    "optimization_tasks",
    "generated_contents",
    "share_links",
    "report_snapshots",
    "cost_tracking",
]


def upgrade() -> None:
    # ═══════════════════════════════════════════════════════════════════════════
    # 第一部分：创建 PostgreSQL ENUM 类型（表创建前必须存在）
    # ═══════════════════════════════════════════════════════════════════════════

    # MerchantRelation.relation_type
    op.execute("CREATE TYPE relation_type_enum AS ENUM ('parent', 'sibling', 'franchise')")

    # Client.mode — 运营模式
    op.execute("CREATE TYPE client_mode_enum AS ENUM ('attack', 'maintain', 'emergency')")

    # Client.onboarding_status — 入驻进度
    op.execute("CREATE TYPE onboarding_status_enum AS ENUM ('pending', 'collected', 'keywords_set', 'completed')")

    # User.role — 仅 admin/viewer 两个角色
    op.execute("CREATE TYPE user_role_enum AS ENUM ('admin', 'viewer')")

    # Keyword.intent_tier — T1/T2/T3 意图层级
    op.execute("CREATE TYPE intent_tier_enum AS ENUM ('T1', 'T2', 'T3')")

    # Keyword.status
    op.execute("CREATE TYPE keyword_status_enum AS ENUM ('active', 'paused', 'archived')")

    # SourceRecord.consistency_status
    op.execute("CREATE TYPE consistency_status_enum AS ENUM ('consistent', 'inconsistent', 'missing')")

    # DiagnosticIssue.severity
    op.execute("CREATE TYPE issue_severity_enum AS ENUM ('critical', 'high', 'medium', 'low')")

    # DiagnosticIssue.status — wont_fix 不是 ignored
    op.execute("CREATE TYPE issue_status_enum AS ENUM ('open', 'in_progress', 'resolved', 'wont_fix')")

    # OptimizationTask.priority
    op.execute("CREATE TYPE task_priority_enum AS ENUM ('urgent', 'high', 'medium', 'low')")

    # OptimizationTask.status
    op.execute("CREATE TYPE task_status_enum AS ENUM ('pending', 'assigned', 'in_progress', 'completed', 'cancelled')")

    # GeneratedContent.status — 含 reviewing
    op.execute("CREATE TYPE content_status_enum AS ENUM ('draft', 'reviewing', 'approved', 'published', 'rejected')")

    # Event.status
    op.execute("CREATE TYPE event_status_enum AS ENUM ('pending', 'processed', 'failed')")

    # ═══════════════════════════════════════════════════════════════════════════
    # 第二部分：创建表（严格对照 ORM 模型，按外键依赖顺序）
    # ═══════════════════════════════════════════════════════════════════════════

    # ─── 1. merchants ──────────────────────────────────────────────────────────
    # ORM: name, category, city, district, address, phone, extra_info
    op.create_table(
        "merchants",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("district", sa.String(100), nullable=True),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("extra_info", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_merchants_name", "merchants", ["name"])

    # ─── 2. merchant_relations ─────────────────────────────────────────────────
    # ORM: merchant_a_id FK, merchant_b_id FK, relation_type ENUM
    # UniqueConstraint: (merchant_a_id, merchant_b_id, relation_type)
    op.create_table(
        "merchant_relations",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "merchant_a_id", UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "merchant_b_id", UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "relation_type",
            sa.Enum("parent", "sibling", "franchise", name="relation_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("merchant_a_id", "merchant_b_id", "relation_type", name="uq_merchant_relation"),
    )

    # ─── 3. clients ────────────────────────────────────────────────────────────
    # ORM: merchant_id FK(RESTRICT), mode ENUM, config JSONB, onboarding_status ENUM, name nullable
    op.create_table(
        "clients",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "merchant_id", UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="RESTRICT"),
            nullable=False, index=True,
        ),
        sa.Column(
            "mode",
            sa.Enum("attack", "maintain", "emergency", name="client_mode_enum", create_type=False),
            nullable=False,
            server_default="maintain",
        ),
        sa.Column("config", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column(
            "onboarding_status",
            sa.Enum("pending", "collected", "keywords_set", "completed", name="onboarding_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("name", sa.String(200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 4. users ──────────────────────────────────────────────────────────────
    # ORM: username(unique), hashed_password, role(admin/viewer), client_ids JSONB
    # 注意：无 merchant_id FK，无 email，无 is_active
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("username", sa.String(100), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("admin", "viewer", name="user_role_enum", create_type=False),
            nullable=False,
            server_default="viewer",
        ),
        sa.Column("client_ids", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"])

    # ─── 5. keywords ───────────────────────────────────────────────────────────
    # ORM: client_id FK, keyword(String(500)), intent_tier(T1/T2/T3),
    #      cluster_id(nullable), seasonal_tags JSONB, status ENUM
    op.create_table(
        "keywords",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("keyword", sa.String(500), nullable=False),
        sa.Column(
            "intent_tier",
            sa.Enum("T1", "T2", "T3", name="intent_tier_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("cluster_id", sa.String(100), nullable=True),
        sa.Column("seasonal_tags", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "status",
            sa.Enum("active", "paused", "archived", name="keyword_status_enum", create_type=False),
            nullable=False,
            server_default="active",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 6. collection_results ─────────────────────────────────────────────────
    # ORM: client_id FK, keyword_id FK, engine, raw_text(NOT NULL),
    #      mentions JSONB[], cited_sources JSONB[], dom_fingerprint,
    #      quality_check_passed(NOT NULL, default false), location JSONB
    op.create_table(
        "collection_results",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "keyword_id", UUID(as_uuid=True),
            sa.ForeignKey("keywords.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("engine", sa.String(50), nullable=False, index=True),
        sa.Column("raw_text", sa.Text, nullable=False),
        sa.Column("mentions", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("cited_sources", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("dom_fingerprint", sa.String(200), nullable=True),
        sa.Column("quality_check_passed", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("location", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 7. source_records ─────────────────────────────────────────────────────
    # ORM: client_id FK, merchant_id FK, platform, field_name, field_value, consistency_status ENUM
    op.create_table(
        "source_records",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "merchant_id", UUID(as_uuid=True),
            sa.ForeignKey("merchants.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("platform", sa.String(100), nullable=False),
        sa.Column("field_name", sa.String(200), nullable=False),
        sa.Column("field_value", sa.Text, nullable=True),
        sa.Column(
            "consistency_status",
            sa.Enum("consistent", "inconsistent", "missing", name="consistency_status_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 8. reverse_models ─────────────────────────────────────────────────────
    # ORM: engine, model_type, factors JSONB, shap_values JSONB, confidence, sample_size
    # 注意：无 client_id，全局模型，无 RLS
    op.create_table(
        "reverse_models",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("engine", sa.String(50), nullable=False, index=True),
        sa.Column("model_type", sa.String(100), nullable=False),
        sa.Column("factors", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("shap_values", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("sample_size", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 9. competitors ────────────────────────────────────────────────────────
    # ORM: client_id FK, competitor_name, source_type, is_confirmed(default false)
    op.create_table(
        "competitors",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("competitor_name", sa.String(200), nullable=False),
        sa.Column("source_type", sa.String(100), nullable=False),
        sa.Column("is_confirmed", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 10. score_history ─────────────────────────────────────────────────────
    # ORM: client_id FK, engine, total_score(NOT NULL), dimension_scores JSONB,
    #      confidence_levels JSONB, raw_score, smoothed_score
    op.create_table(
        "score_history",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("engine", sa.String(50), nullable=False, index=True),
        sa.Column("total_score", sa.Float, nullable=False),
        sa.Column("dimension_scores", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("confidence_levels", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("raw_score", sa.Float, nullable=True),
        sa.Column("smoothed_score", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 11. diagnostic_issues ─────────────────────────────────────────────────
    # ORM: client_id FK, dimension, severity ENUM, impact_score(NOT NULL),
    #      fix_suggestion, fix_difficulty, expected_gain, status ENUM(wont_fix!)
    op.create_table(
        "diagnostic_issues",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("dimension", sa.String(100), nullable=False),
        sa.Column(
            "severity",
            sa.Enum("critical", "high", "medium", "low", name="issue_severity_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("impact_score", sa.Float, nullable=False),
        sa.Column("fix_suggestion", sa.Text, nullable=True),
        sa.Column("fix_difficulty", sa.String(50), nullable=True),
        sa.Column("expected_gain", sa.Float, nullable=True),
        sa.Column(
            "status",
            sa.Enum("open", "in_progress", "resolved", "wont_fix", name="issue_status_enum", create_type=False),
            nullable=False,
            server_default="open",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 12. optimization_tasks ────────────────────────────────────────────────
    # ORM: client_id FK, source_type, source_id(nullable UUID), title, category,
    #      priority ENUM, expected_gain, estimated_hours, roi_score,
    #      status ENUM(default pending), sprint_number, score_before, score_after,
    #      dependency_ids JSONB[], feasibility_check JSONB
    op.create_table(
        "optimization_tasks",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("source_type", sa.String(100), nullable=False),
        sa.Column("source_id", UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column(
            "priority",
            sa.Enum("urgent", "high", "medium", "low", name="task_priority_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("expected_gain", sa.Float, nullable=True),
        sa.Column("estimated_hours", sa.Float, nullable=True),
        sa.Column("roi_score", sa.Float, nullable=True),
        sa.Column(
            "status",
            sa.Enum("pending", "assigned", "in_progress", "completed", "cancelled", name="task_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("sprint_number", sa.Integer, nullable=True),
        sa.Column("score_before", sa.Float, nullable=True),
        sa.Column("score_after", sa.Float, nullable=True),
        sa.Column("dependency_ids", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("feasibility_check", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 13. generated_contents ────────────────────────────────────────────────
    # ORM: client_id FK, task_id FK(SET NULL), platform, content_type,
    #      target_engine(NOT NULL!), content_text(NOT NULL), variant_index(default 0),
    #      quality_check JSONB, ai_trace_flags JSONB, sensitive_flags JSONB,
    #      status ENUM(draft/reviewing/approved/published/rejected)
    op.create_table(
        "generated_contents",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column(
            "task_id", UUID(as_uuid=True),
            sa.ForeignKey("optimization_tasks.id", ondelete="SET NULL"),
            nullable=True, index=True,
        ),
        sa.Column("platform", sa.String(100), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("target_engine", sa.String(50), nullable=False),
        sa.Column("content_text", sa.Text, nullable=False),
        sa.Column("variant_index", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("quality_check", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("ai_trace_flags", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("sensitive_flags", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column(
            "status",
            sa.Enum("draft", "reviewing", "approved", "published", "rejected", name="content_status_enum", create_type=False),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 14. content_citations ─────────────────────────────────────────────────
    # ORM: content_id FK(CASCADE), engine, query, cited_source_text,
    #      first_seen_at(default now()), last_seen_at(default now())
    op.create_table(
        "content_citations",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "content_id", UUID(as_uuid=True),
            sa.ForeignKey("generated_contents.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("engine", sa.String(50), nullable=False),
        sa.Column("query", sa.String(500), nullable=False),
        sa.Column("cited_source_text", sa.Text, nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 15. share_links ───────────────────────────────────────────────────────
    # ORM: client_id FK, token(unique), permissions JSONB, password_hash,
    #      expires_at, is_active(default true)
    op.create_table(
        "share_links",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("token", sa.String(100), nullable=False, unique=True),
        sa.Column("permissions", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("password_hash", sa.String(200), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    # token 的 unique=True 已自动创建索引，此处再建显式索引优化查询
    op.create_index("ix_share_links_token", "share_links", ["token"])

    # ─── 16. report_snapshots ──────────────────────────────────────────────────
    # ORM: client_id FK, label, snapshot_data JSONB
    op.create_table(
        "report_snapshots",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "client_id", UUID(as_uuid=True),
            sa.ForeignKey("clients.id", ondelete="CASCADE"),
            nullable=False, index=True,
        ),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("snapshot_data", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 17. report_access_logs ────────────────────────────────────────────────
    # ORM: share_token(NOT NULL, String(100)), page(NOT NULL, String(200)),
    #      device_type, duration_seconds(Float — 不是 Integer!)
    op.create_table(
        "report_access_logs",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("share_token", sa.String(100), nullable=False, index=True),
        sa.Column("page", sa.String(200), nullable=False),
        sa.Column("device_type", sa.String(50), nullable=True),
        sa.Column("duration_seconds", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 18. audit_logs ────────────────────────────────────────────────────────
    # ORM: user_id(UUID nullable, 非FK), action, target_type, target_id(UUID nullable),
    #      old_value JSONB, new_value JSONB
    op.create_table(
        "audit_logs",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(100), nullable=False),
        sa.Column("target_id", UUID(as_uuid=True), nullable=True),
        sa.Column("old_value", JSONB, nullable=True, server_default=sa.text("'{}'::jsonb")),
        sa.Column("new_value", JSONB, nullable=True, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ─── 19. events ────────────────────────────────────────────────────────────
    # ORM: event_type(index), payload JSONB, status ENUM(default pending),
    #      processed_at(nullable), 复合索引(event_type + status)
    op.create_table(
        "events",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("event_type", sa.String(100), nullable=False, index=True),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column(
            "status",
            sa.Enum("pending", "processed", "failed", name="event_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    # 复合索引：event_type + status — 优化事件队列查询
    op.create_index("ix_events_type_status", "events", ["event_type", "status"])

    # ─── 20. cost_tracking ─────────────────────────────────────────────────────
    # ORM: client_id(NOT NULL, 非FK, index), cost_type, quantity(Integer, NOT NULL),
    #      estimated_cost(Float, NOT NULL, default 0.0)
    # 注意：无 unit_price 字段！client_id 不是外键但 NOT NULL
    op.create_table(
        "cost_tracking",
        sa.Column("id", UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("client_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("cost_type", sa.String(100), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("estimated_cost", sa.Float, nullable=False, server_default=sa.text("0.0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ═══════════════════════════════════════════════════════════════════════════
    # 第三部分：额外索引（用于时间范围查询和分页排序）
    # ═══════════════════════════════════════════════════════════════════════════

    for table in ["collection_results", "score_history", "events", "audit_logs"]:
        op.create_index(f"ix_{table}_created_at", table, ["created_at"])

    # ═══════════════════════════════════════════════════════════════════════════
    # 第四部分：set_updated_at() 触发器函数 + 所有表的 BEFORE UPDATE 触发器
    # ═══════════════════════════════════════════════════════════════════════════

    # 创建通用 updated_at 触发器函数
    # 此函数确保即使通过 jsonb_set() 等原子 SQL 更新也能正确更新 updated_at
    op.execute("""
        CREATE OR REPLACE FUNCTION set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = now();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    # 为所有 20 张表绑定 BEFORE UPDATE 触发器
    for table in ALL_TABLES:
        op.execute(f"""
            CREATE TRIGGER trigger_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION set_updated_at();
        """)

    # ═══════════════════════════════════════════════════════════════════════════
    # 第五部分：Row Level Security（RLS）— 多租户数据隔离
    # ═══════════════════════════════════════════════════════════════════════════
    #
    # 隔离策略逻辑：
    # - 普通用户：只能访问 client_id = current_setting('app.current_client_id')::uuid 的行
    # - 管理员：current_setting('app.is_admin', true)::text = 'true' 时绕过隔离
    # - 系统级操作（Celery）：通过 get_service_session(client_id=None) 设置 is_admin
    # - missing_ok=true 参数：GUC 未设置时返回空字符串而非报错
    #
    # clients 表 — 用 id 字段做隔离（自身就是租户根表）
    op.execute("ALTER TABLE clients ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation ON clients
        USING (
            id = current_setting('app.current_client_id', true)::uuid
            OR current_setting('app.is_admin', true)::text = 'true'
        )
    """)

    # 11 张含 client_id 外键的业务表
    for table in RLS_TABLES_WITH_CLIENT_ID:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (
                client_id = current_setting('app.current_client_id', true)::uuid
                OR current_setting('app.is_admin', true)::text = 'true'
            )
        """)

    # 不启用 RLS 的 7 张表（及原因）：
    # - merchants: 全局商家数据，admin 管理，应用层过滤
    # - merchant_relations: 全局，admin 管理
    # - users: 应用层通过 client_ids JSONB 控制访问，无需行级隔离
    # - reverse_models: 全局逆向工程模型，无租户归属
    # - content_citations: 通过 generated_contents CASCADE 间接保护
    # - report_access_logs: 访问日志，无敏感数据，admin 专用
    # - audit_logs: 系统审计，admin 专用
    # - events: 事件队列，Celery/admin 专用


def downgrade() -> None:
    # ─── 1. 移除 RLS 策略 ──────────────────────────────────────────────────────
    op.execute("DROP POLICY IF EXISTS tenant_isolation ON clients")
    op.execute("ALTER TABLE clients DISABLE ROW LEVEL SECURITY")
    for table in RLS_TABLES_WITH_CLIENT_ID:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    # ─── 2. 移除触发器和函数 ───────────────────────────────────────────────────
    for table in reversed(ALL_TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS trigger_updated_at ON {table}")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")

    # ─── 3. 移除额外索引 ───────────────────────────────────────────────────────
    for table in ["collection_results", "score_history", "events", "audit_logs"]:
        op.drop_index(f"ix_{table}_created_at", table_name=table)
    op.drop_index("ix_events_type_status", table_name="events")
    op.drop_index("ix_share_links_token", table_name="share_links")
    op.drop_index("ix_merchants_name", table_name="merchants")
    op.drop_index("ix_users_username", table_name="users")

    # ─── 4. 按外键依赖逆序删除表 ──────────────────────────────────────────────
    op.drop_table("cost_tracking")
    op.drop_table("events")
    op.drop_table("audit_logs")
    op.drop_table("report_access_logs")
    op.drop_table("report_snapshots")
    op.drop_table("share_links")
    op.drop_table("content_citations")
    op.drop_table("generated_contents")
    op.drop_table("optimization_tasks")
    op.drop_table("diagnostic_issues")
    op.drop_table("score_history")
    op.drop_table("competitors")
    op.drop_table("reverse_models")
    op.drop_table("source_records")
    op.drop_table("collection_results")
    op.drop_table("keywords")
    op.drop_table("users")
    op.drop_table("clients")
    op.drop_table("merchant_relations")
    op.drop_table("merchants")

    # ─── 5. 删除 ENUM 类型 ────────────────────────────────────────────────────
    op.execute("DROP TYPE IF EXISTS event_status_enum")
    op.execute("DROP TYPE IF EXISTS content_status_enum")
    op.execute("DROP TYPE IF EXISTS task_status_enum")
    op.execute("DROP TYPE IF EXISTS task_priority_enum")
    op.execute("DROP TYPE IF EXISTS issue_status_enum")
    op.execute("DROP TYPE IF EXISTS issue_severity_enum")
    op.execute("DROP TYPE IF EXISTS consistency_status_enum")
    op.execute("DROP TYPE IF EXISTS keyword_status_enum")
    op.execute("DROP TYPE IF EXISTS intent_tier_enum")
    op.execute("DROP TYPE IF EXISTS user_role_enum")
    op.execute("DROP TYPE IF EXISTS onboarding_status_enum")
    op.execute("DROP TYPE IF EXISTS client_mode_enum")
    op.execute("DROP TYPE IF EXISTS relation_type_enum")
