"""
评分模块 API 路由

提供 4 个端点（前缀 /api/v1/clients/{client_id}/scoring）：
- GET  /latest          — 按引擎取最新评分
- GET  /history         — 历史评分（默认最近 30 天）
- GET  /diagnoses       — 诊断问题列表（可按 status 过滤）
- POST /recompute       — 异步触发重新计算
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_client_session
from app.models.diagnostic_issue import DiagnosticIssue, IssueStatus
from app.models.score_history import ScoreHistory
from app.schemas.scoring import DiagnosticIssueResponse, ScoreResponse

logger = logging.getLogger("app.scoring.routes")

router = APIRouter(
    prefix="/api/v1/clients/{client_id}/scoring",
    tags=["评分"],
)


@router.get("/latest", response_model=list[ScoreResponse])
async def get_latest_scores(
    client_id: UUID,
    engine: str | None = Query(None, description="引擎名称过滤（doubao / tongyi）"),
    session: AsyncSession = Depends(get_current_client_session),
) -> list[ScoreResponse]:
    """
    按引擎取最新评分。

    - 若指定 engine，则返回该引擎最新一条记录。
    - 若不指定，则返回所有引擎各自最新一条记录。
    """
    stmt = (
        select(ScoreHistory)
        .where(ScoreHistory.client_id == client_id)
        .order_by(ScoreHistory.created_at.desc())
    )
    if engine:
        stmt = stmt.where(ScoreHistory.engine == engine)

    result = await session.execute(stmt)
    all_scores = result.scalars().all()

    # 每个引擎取最新一条
    latest_by_engine: dict[str, ScoreHistory] = {}
    for score in all_scores:
        if score.engine not in latest_by_engine:
            latest_by_engine[score.engine] = score

    return [ScoreResponse.model_validate(s) for s in latest_by_engine.values()]


@router.get("/history", response_model=list[ScoreResponse])
async def get_score_history(
    client_id: UUID,
    days: int = Query(30, ge=1, le=365, description="查询天数范围"),
    engine: str | None = Query(None, description="引擎名称过滤"),
    session: AsyncSession = Depends(get_current_client_session),
) -> list[ScoreResponse]:
    """
    获取历史评分，默认最近 30 天。
    """
    since = datetime.now(tz=timezone.utc) - timedelta(days=days)

    stmt = (
        select(ScoreHistory)
        .where(
            ScoreHistory.client_id == client_id,
            ScoreHistory.created_at >= since,
        )
        .order_by(ScoreHistory.created_at.desc())
    )
    if engine:
        stmt = stmt.where(ScoreHistory.engine == engine)

    result = await session.execute(stmt)
    scores = result.scalars().all()

    return [ScoreResponse.model_validate(s) for s in scores]


@router.get("/diagnoses", response_model=list[DiagnosticIssueResponse])
async def get_diagnoses(
    client_id: UUID,
    status: str | None = Query(None, description="问题状态过滤（open / resolved / in_progress / wont_fix）"),
    session: AsyncSession = Depends(get_current_client_session),
) -> list[DiagnosticIssueResponse]:
    """
    获取诊断问题列表，可按 status 过滤。

    默认返回所有状态的问题，按 created_at 降序排列。
    """
    stmt = (
        select(DiagnosticIssue)
        .where(DiagnosticIssue.client_id == client_id)
        .order_by(DiagnosticIssue.created_at.desc())
    )

    if status:
        try:
            status_enum = IssueStatus(status)
            stmt = stmt.where(DiagnosticIssue.status == status_enum)
        except ValueError:
            logger.warning("get_diagnoses: 无效的 status 值=%r，返回全部", status)

    result = await session.execute(stmt)
    issues = result.scalars().all()

    return [DiagnosticIssueResponse.model_validate(i) for i in issues]


@router.post("/recompute")
async def recompute_scores(
    client_id: UUID,
    session: AsyncSession = Depends(get_current_client_session),
) -> dict:
    """
    异步触发重新计算评分与诊断。

    立即返回 task_id，实际计算在 Celery worker 中异步进行。
    """
    from app.modules.scoring.tasks import compute_scores_for_client  # noqa: PLC0415

    task = compute_scores_for_client.delay(str(client_id))
    logger.info(
        "recompute_scores: 已派发 Celery 任务 client_id=%s task_id=%s",
        client_id,
        task.id,
    )
    return {"task_id": task.id}
