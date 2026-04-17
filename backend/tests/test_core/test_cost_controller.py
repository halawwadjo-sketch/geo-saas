"""费用控制器单元测试"""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cost_controller import DAILY_LIMITS, CostController


@pytest.mark.asyncio
async def test_check_limit_below_limit(db_session: AsyncSession):
    """未达限额时 check_limit 返回 True。"""
    controller = CostController()
    client_id = uuid4()
    result = await controller.check_limit(client_id, "llm_call", db_session)
    assert result is True


@pytest.mark.asyncio
async def test_record_usage_creates_record(db_session: AsyncSession):
    """record_usage 应在 cost_tracking 表创建记录。"""
    controller = CostController()
    client_id = uuid4()

    record = await controller.record_usage(client_id, "llm_call", 1, db_session)

    assert record.id is not None
    assert record.client_id == client_id
    assert record.cost_type == "llm_call"
    assert record.quantity == 1
    assert record.estimated_cost > 0


@pytest.mark.asyncio
async def test_check_limit_unknown_type_always_passes(db_session: AsyncSession):
    """未知费用类型默认放行（不在 DAILY_LIMITS 中）。"""
    controller = CostController()
    client_id = uuid4()
    result = await controller.check_limit(client_id, "unknown_type", db_session)
    assert result is True


@pytest.mark.asyncio
async def test_check_limit_reached(db_session: AsyncSession):
    """达到限额后 check_limit 返回 False。"""
    controller = CostController()
    client_id = uuid4()
    limit = DAILY_LIMITS["llm_call"]

    # 插入超过限额的用量记录
    await controller.record_usage(client_id, "llm_call", limit, db_session)

    result = await controller.check_limit(client_id, "llm_call", db_session)
    assert result is False
