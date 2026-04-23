"""
报告模块 Celery 任务

任务列表：
- generate_snapshot_for_client: 为单个客户生成周报快照
- generate_weekly_snapshots: 遍历所有活跃客户，批量触发快照生成
"""

from __future__ import annotations

import logging
from uuid import UUID

from celery import shared_task

logger = logging.getLogger("app.reports.tasks")


@shared_task(
    bind=True,
    queue="report",
    name="app.modules.reports.tasks.generate_snapshot_for_client",
)
async def generate_snapshot_for_client(self, client_id: str, label: str) -> dict:
    """
    为指定客户生成周报快照（异步 Celery 任务）。

    参数：
    - client_id: 客户 UUID 字符串
    - label: 快照标签（如"2026-W16"）

    返回：
    - {"snapshot_id": str, "client_id": str, "label": str}
    """
    from app.database import get_service_session  # noqa: PLC0415
    from app.modules.reports.service import ReportService  # noqa: PLC0415

    client_uuid = UUID(client_id)
    logger.info(
        "generate_snapshot_for_client: 开始生成快照 client_id=%s label=%r",
        client_id,
        label,
    )

    async with get_service_session(client_id=client_uuid) as session:
        snapshot = await ReportService.create_snapshot(
            client_id=client_uuid,
            label=label,
            session=session,
        )

    logger.info(
        "generate_snapshot_for_client: 快照生成完成 snapshot_id=%s",
        snapshot.id,
    )
    return {
        "snapshot_id": str(snapshot.id),
        "client_id": client_id,
        "label": label,
    }


@shared_task(
    bind=True,
    queue="report",
    name="app.modules.reports.tasks.generate_weekly_snapshots",
)
async def generate_weekly_snapshots(self) -> dict:
    """
    全量周报快照生成（Beat 定时调用）。

    遍历所有 onboarding_status=completed 的客户，
    为每个客户派发 generate_snapshot_for_client 任务。

    返回：
    - {"dispatched": int}
    """
    from datetime import datetime, timezone  # noqa: PLC0415

    from sqlalchemy import select  # noqa: PLC0415

    from app.database import get_service_session  # noqa: PLC0415
    from app.models.client import Client, OnboardingStatus  # noqa: PLC0415

    logger.info("generate_weekly_snapshots: 开始全量周报快照生成")

    # 生成本周标签，格式：YYYY-WNN
    now = datetime.now(tz=timezone.utc)
    iso_year, iso_week, _ = now.isocalendar()
    label = f"{iso_year}-W{iso_week:02d}"

    async with get_service_session() as session:
        result = await session.execute(
            select(Client).where(
                Client.onboarding_status == OnboardingStatus.completed
            )
        )
        clients = result.scalars().all()

    client_ids = [str(c.id) for c in clients]
    logger.info(
        "generate_weekly_snapshots: 发现 %d 个活跃客户，label=%r",
        len(client_ids),
        label,
    )

    for cid in client_ids:
        generate_snapshot_for_client.delay(cid, label)

    return {"dispatched": len(client_ids), "label": label}
