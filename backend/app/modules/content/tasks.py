"""
AI 内容生成 Celery 任务

支持异步后台生成，队列：analysis。
所有 DB 操作使用 get_service_session()（admin bypass，无 RLS）。
"""
from __future__ import annotations

import logging
from uuid import UUID

from celery import shared_task

logger = logging.getLogger("app.content.tasks")


@shared_task(
    bind=True,
    queue="analysis",
    name="app.modules.content.tasks.generate_content_for_client",
)
async def generate_content_for_client(
    self,
    client_id: str,
    platform: str,
    content_type: str,
    variant_count: int = 1,
) -> dict:
    """
    异步生成客户内容任务。

    参数：
    - client_id: 客户 UUID 字符串
    - platform: 目标平台（dianping / amap）
    - content_type: 内容类型（title / description / long_post）
    - variant_count: 生成变体数量

    返回：
    - {"client_id": ..., "generated": N, "content_ids": [...]}
    """
    from app.database import get_service_session
    from app.modules.content.service import content_generation_service

    logger.info(
        "generate_content_for_client: client_id=%s platform=%s type=%s count=%d",
        client_id,
        platform,
        content_type,
        variant_count,
    )

    client_uuid = UUID(client_id)

    async with get_service_session() as session:
        records = await content_generation_service.generate_content(
            client_id=client_uuid,
            platform=platform,
            content_type=content_type,
            variant_count=variant_count,
            session=session,
        )

    content_ids = [str(r.id) for r in records]
    logger.info(
        "generate_content_for_client: 完成 client_id=%s generated=%d",
        client_id,
        len(content_ids),
    )
    return {
        "client_id": client_id,
        "generated": len(content_ids),
        "content_ids": content_ids,
    }
