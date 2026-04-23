"""
生成内容模型 — 对应数据库 generated_contents 表

存储 AI 为客户生成的优化内容，包含平台、内容类型、
质量检查、AI 痕迹标记和敏感词标记等信息。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Enum as SAEnum, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client
    from app.models.optimization_task import OptimizationTask


class ContentStatus(str, enum.Enum):
    """内容状态枚举。"""
    # 草稿
    draft = "draft"
    # 审核中
    reviewing = "reviewing"
    # 已通过
    approved = "approved"
    # 已发布
    published = "published"
    # 已拒绝
    rejected = "rejected"


class GeneratedContent(TimestampMixin, Base):
    """
    生成内容实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - task_id: 关联优化任务 UUID（外键 → optimization_tasks.id，可选）
    - platform: 目标平台
    - content_type: 内容类型
    - target_engine: 目标搜索引擎
    - content_text: 内容正文
    - variant_index: 变体索引（默认 0）
    - quality_check: 质量检查结果 JSONB 对象
    - ai_trace_flags: AI 痕迹标记 JSONB 对象
    - sensitive_flags: 敏感词标记 JSONB 对象
    - status: 内容状态（draft/reviewing/approved/published/rejected）
    """

    __tablename__ = "generated_contents"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 关联优化任务 — 可选，任务删除时置空
    task_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("optimization_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )

    # 目标平台
    platform: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 内容类型
    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 目标搜索引擎
    target_engine: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    # 内容正文
    content_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # 变体索引 — 默认为 0
    variant_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    # 质量检查结果 JSONB 对象 — 默认为空对象
    quality_check: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # AI 痕迹标记 JSONB 对象 — 默认为空对象
    ai_trace_flags: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 敏感词标记 JSONB 对象 — 默认为空对象
    sensitive_flags: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # 内容状态 — 默认为 draft
    status: Mapped[ContentStatus] = mapped_column(
        SAEnum(ContentStatus, name="content_status_enum", create_type=False),
        nullable=False,
        default=ContentStatus.draft,
        server_default=ContentStatus.draft.value,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    # 关联优化任务
    task: Mapped["OptimizationTask | None"] = relationship("OptimizationTask")

    def __repr__(self) -> str:
        return f"<GeneratedContent id={self.id} platform={self.platform!r} status={self.status}>"
