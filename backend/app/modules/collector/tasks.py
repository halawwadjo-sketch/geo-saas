"""
Celery 采集任务

Celery 5.4+ gevent pool 原生支持 async def，直接写。
所有 DB 操作用 get_service_session()（admin bypass，无 RLS）。
"""
from __future__ import annotations

import logging
from uuid import UUID

from celery import shared_task

logger = logging.getLogger("app.collector.tasks")


@shared_task(
    bind=True,
    queue="collection",
    name="app.modules.collector.tasks.collect_all_clients",
)
async def collect_all_clients(self) -> dict:
    """
    全量采集入口（Beat 调用）。

    查询所有活跃客户，分发 collect_for_client 任务。
    """
    from sqlalchemy import select

    from app.database import get_service_session
    from app.models.client import Client, OnboardingStatus

    logger.info("collect_all_clients: 开始全量采集")

    async with get_service_session() as session:
        result = await session.execute(
            select(Client).where(
                Client.onboarding_status == OnboardingStatus.completed
            )
        )
        clients = result.scalars().all()

    client_ids = [str(c.id) for c in clients]
    logger.info("collect_all_clients: 发现 %d 个活跃客户", len(client_ids))

    for client_id in client_ids:
        collect_for_client.delay(client_id)

    return {"dispatched": len(client_ids)}


@shared_task(
    bind=True,
    queue="collection",
    name="app.modules.collector.tasks.collect_for_client",
)
async def collect_for_client(self, client_id: str) -> dict:
    """
    客户级采集入口。

    查询该客户所有启用关键词，按策略过滤，分发单词任务。
    """
    from datetime import datetime, timezone

    from sqlalchemy import select

    from app.database import get_service_session
    from app.models.keyword import Keyword, KeywordStatus
    from app.modules.collector.strategy import should_collect

    logger.info("collect_for_client: client_id=%s", client_id)

    client_uuid = UUID(client_id)

    async with get_service_session(client_id=client_uuid) as session:
        result = await session.execute(
            select(Keyword).where(
                Keyword.client_id == client_uuid,
                Keyword.status == KeywordStatus.active,
            )
        )
        keywords = result.scalars().all()

    engines = ["doubao", "tongyi"]
    dispatched = 0

    for kw in keywords:
        # 策略过滤：检查是否需要采集（last_collected_at 暂用 None，实际应从 DB 读取）
        if not should_collect(kw.keyword, last_collected_at=None):
            logger.debug(
                "collect_for_client: 跳过关键词 keyword=%s（未到采集时间）",
                kw.keyword,
            )
            continue

        for engine in engines:
            collect_single_keyword.delay(client_id, str(kw.id), engine)
            dispatched += 1

    logger.info(
        "collect_for_client: client_id=%s 分发 %d 个采集任务",
        client_id,
        dispatched,
    )
    return {"client_id": client_id, "dispatched": dispatched}


@shared_task(
    bind=True,
    queue="collection",
    name="app.modules.collector.tasks.collect_single_keyword",
)
async def collect_single_keyword(
    self,
    client_id: str,
    keyword_id: str,
    engine: str,
) -> dict:
    """
    单关键词单引擎采集。核心采集逻辑。

    步骤：
    1. 检查 degradation_manager.should_skip_collection(engine)
    2. 从 DB 读取 keyword 信息
    3. 检查 cost_controller.check_limit()
    4. 调用 DualChannelAdapter.query_single(engine, keyword, location)
    5. quality_gate.validate_collection(result.__dict__)
    6. 写入 CollectionResult 到 DB
    7. emit EVENT_COLLECTION_COMPLETED 或 EVENT_COLLECTION_FAILED
    """
    from sqlalchemy import select

    from app.core.cost_controller import cost_controller
    from app.core.quality_gate import quality_gate
    from app.database import get_service_session
    from app.events import EVENT_COLLECTION_COMPLETED, EVENT_COLLECTION_FAILED, event_bus
    from app.models.collection_result import CollectionResult
    from app.models.keyword import Keyword
    from app.modules.collector.degradation import degradation_manager
    from app.modules.collector.dual_channel import DualChannelAdapter

    logger.info(
        "collect_single_keyword: client_id=%s keyword_id=%s engine=%s",
        client_id,
        keyword_id,
        engine,
    )

    # 1. 降级检查
    if degradation_manager.should_skip_collection(engine):
        logger.warning(
            "collect_single_keyword: 引擎处于人工介入级别，跳过采集 engine=%s",
            engine,
        )
        return {"skipped": True, "reason": "manual_intervention"}

    client_uuid = UUID(client_id)
    keyword_uuid = UUID(keyword_id)

    # 2. 从 DB 读取 keyword
    async with get_service_session(client_id=client_uuid) as session:
        result = await session.execute(
            select(Keyword).where(Keyword.id == keyword_uuid)
        )
        keyword_obj = result.scalar_one_or_none()

    if keyword_obj is None:
        logger.error(
            "collect_single_keyword: 关键词不存在 keyword_id=%s",
            keyword_id,
        )
        return {"error": "keyword_not_found"}

    keyword_text = keyword_obj.keyword

    # 3. 成本限额检查
    async with get_service_session(client_id=client_uuid) as session:
        allowed = await cost_controller.check_limit(
            client_id=client_uuid,
            cost_type="playwright_collect",
            session=session,
        )
        if not allowed:
            logger.warning(
                "collect_single_keyword: 客户已达今日采集限额 client_id=%s",
                client_id,
            )
            return {"skipped": True, "reason": "cost_limit_exceeded"}

    # 4. 执行采集
    adapter = DualChannelAdapter()
    try:
        raw_result = await adapter.query_single(engine, keyword_text, location=None)
    except Exception as exc:
        logger.error(
            "collect_single_keyword: 采集异常 engine=%s keyword=%s error=%s",
            engine,
            keyword_text,
            exc,
        )
        degradation_manager.record_failure(engine, str(exc))
        async with get_service_session(client_id=client_uuid) as session:
            await event_bus.emit(
                EVENT_COLLECTION_FAILED,
                {
                    "client_id": client_id,
                    "keyword_id": keyword_id,
                    "engine": engine,
                    "error": str(exc),
                },
                session=session,
            )
        return {"success": False, "error": str(exc)}

    if not raw_result.success:
        degradation_manager.record_failure(engine, raw_result.error_message or "unknown")
        async with get_service_session(client_id=client_uuid) as session:
            await event_bus.emit(
                EVENT_COLLECTION_FAILED,
                {
                    "client_id": client_id,
                    "keyword_id": keyword_id,
                    "engine": engine,
                    "error": raw_result.error_message,
                },
                session=session,
            )
        return {"success": False, "error": raw_result.error_message}

    # 5. 质量检查
    result_dict = {
        "raw_text": raw_result.raw_text,
        "mentions": [
            {
                "merchant_name": m.merchant_name,
                "position": m.position,
                "context": m.context,
                "mention_type": m.mention_type,
                "confidence": m.confidence,
            }
            for m in raw_result.mentions
        ],
        "engine": raw_result.engine,
    }
    quality_passed = quality_gate.validate_collection(result_dict)

    # 6. 写入 CollectionResult
    mentions_json = result_dict["mentions"]
    cited_sources_json = [
        {"url": s.url, "title": s.title, "domain": s.domain}
        for s in raw_result.sources
    ]

    async with get_service_session(client_id=client_uuid) as session:
        collection_record = CollectionResult(
            client_id=client_uuid,
            keyword_id=keyword_uuid,
            engine=engine,
            raw_text=raw_result.raw_text,
            mentions=mentions_json,
            cited_sources=cited_sources_json,
            quality_check_passed=quality_passed,
            location={},
        )
        session.add(collection_record)
        await session.flush()

        # 记录用量
        await cost_controller.record_usage(
            client_id=client_uuid,
            cost_type="playwright_collect",
            quantity=1,
            session=session,
        )

        # 7. 发布事件
        await event_bus.emit(
            EVENT_COLLECTION_COMPLETED,
            {
                "client_id": client_id,
                "keyword_id": keyword_id,
                "engine": engine,
                "collection_result_id": str(collection_record.id),
                "quality_passed": quality_passed,
            },
            session=session,
        )

    degradation_manager.record_success(engine)

    logger.info(
        "collect_single_keyword: 完成 engine=%s keyword=%s quality_passed=%s",
        engine,
        keyword_text,
        quality_passed,
    )
    return {
        "success": True,
        "engine": engine,
        "keyword": keyword_text,
        "quality_passed": quality_passed,
    }


@shared_task(
    bind=True,
    queue="analysis",
    name="app.modules.collector.tasks.update_reverse_models",
)
async def update_reverse_models(self) -> dict:
    """更新逆向工程模型（占位）。待 Step 9 完善。"""
    logger.info("update_reverse_models: 占位实现，待 Step 9 完善")
    return {"status": "placeholder"}


@shared_task(
    bind=True,
    queue="report",
    name="app.modules.collector.tasks.generate_weekly_snapshots",
)
async def generate_weekly_snapshots(self) -> dict:
    """生成周报快照（占位）。待 Step 10 完善。"""
    logger.info("generate_weekly_snapshots: 占位实现，待 Step 10 完善")
    return {"status": "placeholder"}
