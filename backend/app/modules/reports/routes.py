"""
报告中心 API 路由

前缀：/api/v1/clients/{client_id}/reports
所有端点需要 get_current_client_session 依赖（多租户权限验证）。

端点：
- GET  /                   快照列表（时间倒序）
- GET  /{snapshot_id}      快照详情（含完整 snapshot_data）
- POST /generate           触发生成本周报告
"""
from __future__ import annotations

import logging
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_client_session
from app.models.report_snapshot import ReportSnapshot
from app.schemas.reports import (
    GenerateReportRequest,
    ReportSnapshotDetailResponse,
    ReportSnapshotResponse,
)

logger = logging.getLogger("app.reports.routes")

router = APIRouter(
    prefix="/api/v1/clients/{client_id}/reports",
    tags=["报告中心"],
)


@router.get("/", response_model=list[ReportSnapshotResponse])
async def list_reports(
    client_id: UUID,
    session: AsyncSession = Depends(get_current_client_session),
) -> list[ReportSnapshotResponse]:
    """获取报告快照列表，时间倒序。"""
    stmt = (
        select(ReportSnapshot)
        .where(ReportSnapshot.client_id == client_id)
        .order_by(ReportSnapshot.created_at.desc())
    )
    result = await session.execute(stmt)
    snapshots = result.scalars().all()
    return [ReportSnapshotResponse.from_snapshot(s) for s in snapshots]


@router.get("/{snapshot_id}", response_model=ReportSnapshotDetailResponse)
async def get_report(
    client_id: UUID,
    snapshot_id: UUID,
    session: AsyncSession = Depends(get_current_client_session),
) -> ReportSnapshotDetailResponse:
    """获取报告快照详情，包含完整 snapshot_data。"""
    result = await session.execute(
        select(ReportSnapshot).where(
            ReportSnapshot.id == snapshot_id,
            ReportSnapshot.client_id == client_id,
        )
    )
    snapshot = result.scalar_one_or_none()

    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"报告快照不存在：snapshot_id={snapshot_id}",
        )

    return ReportSnapshotDetailResponse.from_snapshot(snapshot)


@router.post("/generate", response_model=ReportSnapshotResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    client_id: UUID,
    request: GenerateReportRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> ReportSnapshotResponse:
    """触发生成报告快照。"""
    from app.modules.reports.service import ReportService  # noqa: PLC0415

    snapshot = await ReportService.create_snapshot(
        client_id=client_id,
        label=request.label,
        session=session,
    )

    logger.info(
        "generate_report: 已生成快照 client_id=%s label=%r snapshot_id=%s",
        client_id,
        request.label,
        snapshot.id,
    )
    return ReportSnapshotResponse.from_snapshot(snapshot)
