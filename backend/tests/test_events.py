"""
事件总线单元/集成测试

覆盖：
- emit() 写入 events 表，状态为 pending
- process() 调用已注册 handler，状态更新为 processed
- process() handler 抛异常时状态更新为 failed
- Celery 任务触发（mock _trigger_celery）
"""
from __future__ import annotations

from unittest.mock import patch
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events import EVENT_COLLECTION_COMPLETED, EventBus
from app.models.event import Event, EventStatus


@pytest.mark.asyncio
async def test_emit_creates_pending_event(db_session: AsyncSession):
    """emit() 应在 events 表创建 pending 状态的记录。"""
    bus = EventBus()
    payload = {"client_id": "test-client-123", "keyword_id": "kw-456"}

    # mock _trigger_celery，避免实际触发 Celery（无需 Redis/broker）
    with patch.object(bus, "_trigger_celery", return_value=None):
        event = await bus.emit(EVENT_COLLECTION_COMPLETED, payload, db_session)

    assert event.id is not None
    assert event.event_type == EVENT_COLLECTION_COMPLETED
    assert event.status == EventStatus.pending
    assert event.payload == payload
    assert event.processed_at is None

    # 验证确实写入了数据库
    result = await db_session.execute(select(Event).where(Event.id == event.id))
    db_event = result.scalar_one_or_none()
    assert db_event is not None
    assert db_event.status == EventStatus.pending


@pytest.mark.asyncio
async def test_process_calls_handler_and_marks_processed(db_session: AsyncSession):
    """process() 应调用 handler 并将状态更新为 processed。"""
    bus = EventBus()

    # 注册 mock handler
    handler_called_with: list[dict] = []

    async def mock_handler(payload: dict) -> None:
        handler_called_with.append(payload)

    bus.subscribe(EVENT_COLLECTION_COMPLETED, mock_handler)

    # 先插入事件
    event = Event(
        event_type=EVENT_COLLECTION_COMPLETED,
        payload={"client_id": "client-1"},
        status=EventStatus.pending,
    )
    db_session.add(event)
    await db_session.flush()
    await db_session.refresh(event)

    # 处理事件
    await bus.process(event.id, db_session)

    # 验证 handler 被调用
    assert len(handler_called_with) == 1
    assert handler_called_with[0] == {"client_id": "client-1"}

    # 验证状态更新
    assert event.status == EventStatus.processed
    assert event.processed_at is not None


@pytest.mark.asyncio
async def test_process_marks_failed_on_handler_exception(db_session: AsyncSession):
    """handler 抛出异常时，事件状态应更新为 failed。"""
    bus = EventBus()

    async def failing_handler(payload: dict) -> None:
        raise RuntimeError("模拟处理器异常")

    bus.subscribe("test.event.type", failing_handler)

    event = Event(
        event_type="test.event.type",
        payload={"data": "test"},
        status=EventStatus.pending,
    )
    db_session.add(event)
    await db_session.flush()
    await db_session.refresh(event)

    with pytest.raises(RuntimeError):
        await bus.process(event.id, db_session)

    assert event.status == EventStatus.failed


@pytest.mark.asyncio
async def test_process_nonexistent_event_is_safe(db_session: AsyncSession):
    """处理不存在的 event_id 不应抛出异常。"""
    bus = EventBus()
    nonexistent_id = UUID("00000000-0000-0000-0000-000000000001")
    # 不应抛出异常
    await bus.process(nonexistent_id, db_session)


@pytest.mark.asyncio
async def test_multiple_handlers_all_called(db_session: AsyncSession):
    """同一事件类型的多个 handler 都应被依次调用。"""
    bus = EventBus()
    call_order: list[str] = []

    async def handler_a(payload: dict) -> None:
        call_order.append("A")

    async def handler_b(payload: dict) -> None:
        call_order.append("B")

    bus.subscribe("multi.test", handler_a)
    bus.subscribe("multi.test", handler_b)

    event = Event(
        event_type="multi.test",
        payload={},
        status=EventStatus.pending,
    )
    db_session.add(event)
    await db_session.flush()
    await db_session.refresh(event)

    await bus.process(event.id, db_session)

    assert call_order == ["A", "B"]
