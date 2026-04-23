"""
报告模块 Pydantic v2 请求/响应 Schema
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GenerateReportRequest(BaseModel):
    """生成报告快照的请求体。"""

    model_config = ConfigDict(from_attributes=True)

    label: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="快照标签，如 '2026-W16' 或 '2026-04-18'",
    )


class ReportSnapshotResponse(BaseModel):
    """报告快照列表项响应体（不含 snapshot_data）。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    period_start: str = Field(description="周期开始日期（ISO 格式）")
    period_end: str = Field(description="周期结束日期（ISO 格式）")
    created_at: datetime

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "ReportSnapshotResponse":
        """从 ReportSnapshot ORM 实例构建响应体。"""
        period = snapshot.snapshot_data.get("period", {}) if snapshot.snapshot_data else {}
        return cls(
            id=snapshot.id,
            label=snapshot.label,
            period_start=period.get("start", ""),
            period_end=period.get("end", ""),
            created_at=snapshot.created_at,
        )


class ReportSnapshotDetailResponse(BaseModel):
    """报告快照详情响应体（含完整 snapshot_data）。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    period_start: str = Field(description="周期开始日期（ISO 格式）")
    period_end: str = Field(description="周期结束日期（ISO 格式）")
    snapshot_data: dict[str, Any] = Field(description="完整聚合数据")
    created_at: datetime

    @classmethod
    def from_snapshot(cls, snapshot: Any) -> "ReportSnapshotDetailResponse":
        """从 ReportSnapshot ORM 实例构建详情响应体。"""
        period = snapshot.snapshot_data.get("period", {}) if snapshot.snapshot_data else {}
        return cls(
            id=snapshot.id,
            label=snapshot.label,
            period_start=period.get("start", ""),
            period_end=period.get("end", ""),
            snapshot_data=snapshot.snapshot_data or {},
            created_at=snapshot.created_at,
        )


class AsyncTaskResponse(BaseModel):
    """异步任务响应体（返回 Celery task_id）。"""

    model_config = ConfigDict(from_attributes=True)

    task_id: str = Field(description="Celery 任务 ID")
    status: str = Field(default="queued", description="任务状态")


class ReportSnapshotListResponse(BaseModel):
    """报告快照分页列表响应体。"""

    model_config = ConfigDict(from_attributes=True)

    items: list[ReportSnapshotResponse]
    total: int
    page: int
    limit: int
