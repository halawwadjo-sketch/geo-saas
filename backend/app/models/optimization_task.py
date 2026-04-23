"""
优化任务模型 — 对应数据库 optimization_tasks 表

存储为客户生成的优化任务，包含优先级、ROI 评分、
冲刺分配和执行状态等信息，驱动优化工作流。
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Enum as SAEnum, Float, ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.client import Client


class TaskPriority(str, enum.Enum):
    """任务优先级枚举。"""
    # 紧急：需立即处理
    urgent = "urgent"
    # 高：应优先安排
    high = "high"
    # 中：正常优先级
    medium = "medium"
    # 低：可延后处理
    low = "low"


class TaskStatus(str, enum.Enum):
    """任务执行状态枚举。"""
    # 待处理
    pending = "pending"
    # 已分配
    assigned = "assigned"
    # 执行中
    in_progress = "in_progress"
    # 已完成
    completed = "completed"
    # 已取消
    cancelled = "cancelled"


class OptimizationTask(TimestampMixin, Base):
    """
    优化任务实体。

    字段：
    - client_id: 所属客户 UUID（外键 → clients.id）
    - source_type: 任务来源类型
    - source_id: 任务来源 ID（可选）
    - title: 任务标题
    - category: 任务分类
    - priority: 优先级（urgent/high/medium/low）
    - expected_gain: 预期收益（可选）
    - estimated_hours: 预估工时（可选）
    - roi_score: ROI 评分（可选）
    - status: 执行状态（pending/assigned/in_progress/completed/cancelled）
    - sprint_number: 冲刺编号（可选）
    - score_before: 优化前得分（可选）
    - score_after: 优化后得分（可选）
    - dependency_ids: 依赖任务 ID 列表 JSONB 数组
    - feasibility_check: 可行性检查 JSONB 对象
    """

    __tablename__ = "optimization_tasks"

    # 所属客户 — 外键约束，客户删除时级联删除
    client_id: Mapped[UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # 任务来源类型
    source_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 任务来源 ID — 可选
    source_id: Mapped[UUID | None] = mapped_column(
        nullable=True,
    )

    # 任务标题
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # 任务分类
    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 优先级 — 使用 PostgreSQL 原生 ENUM 类型
    priority: Mapped[TaskPriority] = mapped_column(
        SAEnum(TaskPriority, name="task_priority_enum", create_type=False),
        nullable=False,
    )

    # 预期收益 — 可选
    expected_gain: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 预估工时 — 可选
    estimated_hours: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # ROI 评分 — 可选
    roi_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 执行状态 — 默认为 pending
    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus, name="task_status_enum", create_type=False),
        nullable=False,
        default=TaskStatus.pending,
        server_default=TaskStatus.pending.value,
    )

    # 冲刺编号 — 可选
    sprint_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # 优化前得分 — 可选
    score_before: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 优化后得分 — 可选
    score_after: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    # 依赖任务 ID 列表 JSONB 数组 — 默认为空数组
    dependency_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )

    # 可行性检查 JSONB 对象 — 默认为空对象
    feasibility_check: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )

    # ─── 关联关系 ────────────────────────────────────────────────────────────────

    # 关联所属客户
    client: Mapped["Client"] = relationship("Client")

    def __repr__(self) -> str:
        return f"<OptimizationTask id={self.id} title={self.title!r} status={self.status}>"
