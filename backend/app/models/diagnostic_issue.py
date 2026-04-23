"""
诊断问题模型 — 对应数据库 diagnostic_issues 表

存储客户 GEO 诊断中发现的问题，
包含维度、严重级别、影响分数和修复建议。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Enum as SAEnum, Float, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class IssueSeverity(str, enum.Enum):
    """问题严重级别枚举。"""
    # 关键：严重影响排名，需立即修复
    critical = "critical"
    # 高：明显影响，应优先处理
    high = "high"
    # 中：有一定影响，建议修复
    medium = "medium"
    # 低：影响较小，可延后处理
    low = "low"


class IssueStatus(str, enum.Enum):
    """问题处理状态枚举。"""
    # 待处理
    open = "open"
    # 处理中
    in_progress = "in_progress"
    # 已解决
    resolved = "resolved"
    # 不修复
    wont_fix = "wont_fix"


class DiagnosticIssue(TimestampMixin, Base):
    """
    诊断问题实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - dimension: 问题所属维度
    - severity: 严重级别（critical/high/medium/low）
    - impact_score: 影响分数
    - fix_suggestion: 修复建议（可选）
    - fix_difficulty: 修复难度（可选）
    - expected_gain: 预期收益（可选）
    - status: 处理状态（open/in_progress/resolved/wont_fix）
    """

    __tablename__ = "diagnostic_issues"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 问题所属维度
    dimension: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 严重级别 — 使用 PostgreSQL 原生 ENUM 类型
    severity: Mapped[IssueSeverity] = mapped_column(
        SAEnum(IssueSeverity, name="issue_severity_enum", create_type=False),
        nullable=False,
    )

    # 影响分数
    impact_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    # 修复建议 — 可选
    fix_suggestion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # 修复难度 — 可选
    fix_difficulty: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    # 预期收益 — 可选
    expected_gain: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 处理状态 — 默认为 open
    status: Mapped[IssueStatus] = mapped_column(
        SAEnum(IssueStatus, name="issue_status_enum", create_type=False),
        nullable=False,
        default=IssueStatus.open,
        server_default=IssueStatus.open.value,
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<DiagnosticIssue id={self.id} dimension={self.dimension!r} severity={self.severity}>"
