"""
采集器业务编排服务

触发采集任务、查询状态、读取结果、健康检查。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from app.modules.collector.base import AdapterStatus
from app.modules.collector.dual_channel import DualChannelAdapter
from app.modules.collector.mention_extractor import MentionExtractor
from app.schemas.collector import (
    CollectionResultResponse,
    HealthResponse,
    StatusResponse,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.schemas.collector import TriggerRequest

logger = logging.getLogger("app.collector.service")


class CollectorService:
    """采集器业务编排：触发采集、查询状态、读取结果。"""

    def __init__(self) -> None:
        self.dual_channel = DualChannelAdapter()
        self.extractor = MentionExtractor()

    async def trigger_collection(
        self,
        request: TriggerRequest,
        session: AsyncSession,
    ) -> dict:
        """
        触发采集任务（通过 Celery 异步执行）。

        流程：
        1. 查询客户关联的关键词列表
        2. 过滤冷却期内的关键词（force=True 时跳过）
        3. 提交 Celery 异步任务
        4. 返回任务 ID 和待采集关键词数
        """
        from sqlalchemy import select  # noqa: PLC0415

        from app.models.keyword import Keyword  # noqa: PLC0415

        # 查询关键词
        stmt = select(Keyword).where(Keyword.client_id == request.client_id)
        if request.keyword_ids:
            stmt = stmt.where(Keyword.id.in_(request.keyword_ids))

        result = await session.execute(stmt)
        keywords = result.scalars().all()

        if not keywords:
            return {
                "status": "no_keywords",
                "message": "未找到待采集的关键词",
                "task_count": 0,
            }

        # 提交 Celery 异步任务
        task_ids: list[str] = []
        for kw in keywords:
            for engine in request.engines:
                try:
                    from app.modules.collector.tasks import collect_keyword_task  # noqa: PLC0415

                    task = collect_keyword_task.delay(
                        client_id=str(request.client_id),
                        keyword_id=str(kw.id),
                        keyword_text=kw.text,
                        engine=engine,
                        force=request.force,
                    )
                    task_ids.append(task.id)
                except Exception as exc:
                    logger.error("提交采集任务失败: %s", exc)
                    # Celery 不可用时直接记录，不中断
                    task_ids.append(f"error:{exc}")

        return {
            "status": "submitted",
            "message": f"已提交 {len(task_ids)} 个采集任务",
            "task_count": len(task_ids),
            "task_ids": task_ids,
        }

    async def get_status(
        self, client_id: UUID, session: AsyncSession
    ) -> StatusResponse:
        """查询客户的采集状态。"""
        from sqlalchemy import func, select  # noqa: PLC0415

        from app.models.collection_result import CollectionResult  # noqa: PLC0415
        from app.models.keyword import Keyword  # noqa: PLC0415

        # 统计待采集关键词数
        keyword_count_stmt = (
            select(func.count()).select_from(Keyword).where(Keyword.client_id == client_id)
        )
        keyword_result = await session.execute(keyword_count_stmt)
        pending_keywords = keyword_result.scalar() or 0

        # 查询最近一次采集时间
        last_stmt = (
            select(CollectionResult.created_at)
            .where(CollectionResult.client_id == client_id)
            .order_by(CollectionResult.created_at.desc())
            .limit(1)
        )
        last_result = await session.execute(last_stmt)
        last_row = last_result.scalar_one_or_none()

        return StatusResponse(
            running_tasks=0,  # 需要 Celery inspect 获取，此处简化为 0
            pending_keywords=pending_keywords,
            last_collection=last_row,
        )

    async def get_results(
        self, client_id: UUID, session: AsyncSession, limit: int = 50
    ) -> list[CollectionResultResponse]:
        """获取客户的采集结果列表。"""
        from sqlalchemy import select  # noqa: PLC0415

        from app.models.collection_result import CollectionResult  # noqa: PLC0415

        stmt = (
            select(CollectionResult)
            .where(CollectionResult.client_id == client_id)
            .order_by(CollectionResult.created_at.desc())
            .limit(limit)
        )
        result = await session.execute(stmt)
        rows = result.scalars().all()

        return [
            CollectionResultResponse(
                id=row.id,
                client_id=row.client_id,
                keyword_id=row.keyword_id,
                engine=row.engine,
                raw_text=row.raw_text,
                mentions_count=len(row.mentions) if row.mentions else 0,
                collected_at=row.created_at,
                quality_check_passed=row.quality_check_passed,
            )
            for row in rows
        ]

    async def get_health(self) -> HealthResponse:
        """获取采集器健康状态。"""
        try:
            doubao_status = await self.dual_channel.doubao.health_check()
        except Exception:
            doubao_status = AdapterStatus.offline

        try:
            tongyi_status = await self.dual_channel.tongyi.health_check()
        except Exception:
            tongyi_status = AdapterStatus.offline

        return HealthResponse(
            doubao=doubao_status.value,
            tongyi=tongyi_status.value,
            last_check=datetime.now(timezone.utc),
        )
