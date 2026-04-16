"""
事件总线模块 — 基于 PostgreSQL events 表的轻量级事件系统

设计原则：
- 事件发布（emit）：写入 DB + 触发 Celery 任务，保证持久化
- 事件处理（process）：从 DB 读取，调用已注册 handler
- FastAPI 和 Celery 任务统一使用同一 async 接口
"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event, EventStatus

logger = logging.getLogger("app.events")

# ─── 事件类型常量 ──────────────────────────────────────────────────────────────
# 10 个核心事件类型，驱动模块间异步协作
EVENT_CLIENT_CREATED = "client.created"
EVENT_CLIENT_ONBOARDED = "client.onboarded"
EVENT_COLLECTION_STARTED = "collection.started"
EVENT_COLLECTION_COMPLETED = "collection.completed"
EVENT_COLLECTION_FAILED = "collection.failed"
EVENT_SCORE_UPDATED = "score.updated"
EVENT_DIAGNOSIS_COMPLETED = "diagnosis.completed"
EVENT_TASK_CREATED = "task.created"
EVENT_CONTENT_GENERATED = "content.generated"
EVENT_REPORT_SNAPSHOT_CREATED = "report.snapshot.created"

# Handler 类型：接受事件 payload dict，返回 Awaitable（协程）
EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class EventBus:
    """
    轻量级事件总线。

    发布/订阅机制：
    - emit(): 写入 events 表 + 触发 Celery process_event 任务
    - subscribe(): 注册事件处理器
    - process(): 执行已注册 handler，更新事件状态

    线程安全：handler 注册在应用启动时完成（单线程），运行时只读。
    """

    def __init__(self) -> None:
        # event_type -> list of handlers
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """注册事件处理器。同一事件可有多个 handler，按注册顺序调用。"""
        self._handlers[event_type].append(handler)
        logger.debug("事件处理器已注册：event_type=%r handler=%r", event_type, handler)

    async def emit(
        self,
        event_type: str,
        payload: dict[str, Any],
        session: AsyncSession,
    ) -> Event:
        """
        发布事件：写入 events 表（pending 状态），然后触发 Celery 任务异步处理。

        参数：
        - event_type: 事件类型（使用模块级常量）
        - payload: 事件负载，必须可 JSON 序列化
        - session: 数据库 session（调用方提供，共享事务）

        返回：
        - 已创建的 Event 对象（包含生成的 id）
        """
        event = Event(
            event_type=event_type,
            payload=payload,
            status=EventStatus.pending,
        )
        session.add(event)
        await session.flush()  # flush 获取 DB 生成的 id
        await session.refresh(event)

        logger.info(
            "事件已发布：event_type=%r event_id=%s",
            event_type,
            event.id,
        )

        # 触发 Celery 任务异步处理（将 UUID 序列化为 str）
        self._trigger_celery(str(event.id))

        return event

    def _trigger_celery(self, event_id: str) -> None:
        """
        触发 Celery 任务处理事件。

        Celery 不可用时降级：记录警告，不阻断主流程。
        独立为方法，便于测试时 mock。
        """
        try:
            from celery_app import app as celery_app  # noqa: PLC0415
            celery_app.send_task(
                "app.events.process_event_task",
                args=[event_id],
            )
        except Exception as exc:
            # Celery 不可用时降级：记录警告，不阻断主流程
            logger.warning("Celery 任务触发失败（降级处理）：%s", exc)

    async def process(
        self,
        event_id: UUID | str,
        session: AsyncSession,
    ) -> None:
        """
        处理事件：从 DB 读取事件，依次调用所有已注册 handler，更新状态。

        参数：
        - event_id: 事件 UUID
        - session: 数据库 session

        行为：
        - 成功：状态更新为 processed，processed_at 设为当前时间
        - 失败：状态更新为 failed，异常向上传播
        - 无 handler：状态仍更新为 processed（空操作视为成功）
        """
        if isinstance(event_id, str):
            event_id = UUID(event_id)

        # 查询事件
        result = await session.execute(
            select(Event).where(Event.id == event_id)
        )
        event = result.scalar_one_or_none()

        if event is None:
            logger.warning("事件不存在：event_id=%s", event_id)
            return

        handlers = self._handlers.get(event.event_type, [])
        logger.debug(
            "处理事件：event_type=%r event_id=%s handlers=%d",
            event.event_type,
            event_id,
            len(handlers),
        )

        try:
            for handler in handlers:
                await handler(event.payload)

            # 所有 handler 成功 → 标记为已处理
            event.status = EventStatus.processed
            event.processed_at = datetime.now(tz=timezone.utc)
            logger.info("事件处理成功：event_id=%s", event_id)

        except Exception as exc:
            # 任意 handler 失败 → 标记为失败
            event.status = EventStatus.failed
            logger.error("事件处理失败：event_id=%s error=%s", event_id, exc)
            raise

        await session.flush()


# 全局 EventBus 单例 — 应用启动时由 events_registry 注册 handler
event_bus = EventBus()
