"""
Celery 评分任务

所有 DB 操作用 get_service_session()（admin bypass，无 RLS）。
模式严格对齐 app/modules/collector/tasks.py。
"""
from __future__ import annotations

import logging
from uuid import UUID

from celery import shared_task

logger = logging.getLogger("app.scoring.tasks")


@shared_task(
    bind=True,
    queue="analysis",
    name="app.modules.scoring.tasks.compute_all_scores",
)
async def compute_all_scores(self) -> dict:
    """
    全量评分入口（Beat 调用）。

    查询所有 onboarding_status=completed 客户，
    逐一派发 compute_scores_for_client 任务。
    """
    from sqlalchemy import select

    from app.database import get_service_session
    from app.models.client import Client, OnboardingStatus

    logger.info("compute_all_scores: 开始全量评分")

    async with get_service_session() as session:
        result = await session.execute(
            select(Client).where(
                Client.onboarding_status == OnboardingStatus.completed
            )
        )
        clients = result.scalars().all()

    client_ids = [str(c.id) for c in clients]
    logger.info("compute_all_scores: 发现 %d 个已完成入驻客户", len(client_ids))

    for client_id in client_ids:
        compute_scores_for_client.delay(client_id)

    return {"dispatched": len(client_ids)}


@shared_task(
    bind=True,
    queue="analysis",
    name="app.modules.scoring.tasks.compute_scores_for_client",
)
async def compute_scores_for_client(self, client_id: str) -> dict:
    """
    客户级评分任务。

    步骤：
    1. 调用 ScoringService.compute_scores() 计算并写入评分
    2. 调用 DiagnosisEngine.run_diagnosis() 生成诊断问题
    3. 发布 EVENT_SCORE_UPDATED 和 EVENT_DIAGNOSIS_COMPLETED 事件
    """
    from app.database import get_service_session
    from app.events import EVENT_DIAGNOSIS_COMPLETED, EVENT_SCORE_UPDATED, event_bus
    from app.modules.scoring.diagnosis import DiagnosisEngine
    from app.modules.scoring.service import ScoringService

    logger.info("compute_scores_for_client: client_id=%s", client_id)

    client_uuid = UUID(client_id)
    service = ScoringService()
    diagnosis_engine = DiagnosisEngine()

    # 1. 计算评分
    async with get_service_session() as session:
        score_records = await service.compute_scores(
            client_id=client_uuid,
            session=session,
        )
        await session.commit()

    if not score_records:
        logger.warning(
            "compute_scores_for_client: 评分计算返回空列表 client_id=%s",
            client_id,
        )
        return {"client_id": client_id, "scores": 0, "issues": 0}

    score_ids = [str(r.id) for r in score_records]
    total_scores = {r.engine: r.total_score for r in score_records}
    logger.info(
        "compute_scores_for_client: 完成评分 client_id=%s engines=%s",
        client_id,
        list(total_scores.keys()),
    )

    # 2. 执行诊断
    async with get_service_session() as session:
        issues = await diagnosis_engine.run_diagnosis(
            client_id=client_uuid,
            session=session,
        )
        await session.commit()

    issue_count = len(issues)
    logger.info(
        "compute_scores_for_client: 诊断完成 client_id=%s issues=%d",
        client_id,
        issue_count,
    )

    # 3. 发布事件
    async with get_service_session() as session:
        await event_bus.emit(
            EVENT_SCORE_UPDATED,
            {
                "client_id": client_id,
                "score_ids": score_ids,
                "total_scores": total_scores,
            },
            session=session,
        )
        await event_bus.emit(
            EVENT_DIAGNOSIS_COMPLETED,
            {
                "client_id": client_id,
                "issue_count": issue_count,
            },
            session=session,
        )
        await session.commit()

    return {
        "client_id": client_id,
        "scores": len(score_records),
        "issues": issue_count,
    }
