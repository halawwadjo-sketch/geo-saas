"""知识图谱服务集成测试"""
from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.knowledge_graph import KnowledgeGraphService


async def _create_merchant(db_session: AsyncSession):
    """创建测试商家。"""
    from app.models.merchant import Merchant

    merchant = Merchant(name="测试商家", category="餐饮")
    db_session.add(merchant)
    await db_session.flush()
    await db_session.refresh(merchant)
    return merchant


@pytest.mark.asyncio
async def test_update_and_get_merchant_extra(db_session: AsyncSession):
    """update_merchant_extra + get_merchant_extra 应正确读写。"""
    service = KnowledgeGraphService()
    merchant = await _create_merchant(db_session)

    await service.update_merchant_extra(
        merchant.id, "business_hours", "09:00-22:00", db_session
    )

    value = await service.get_merchant_extra(merchant.id, "business_hours", db_session)
    assert value == "09:00-22:00"


@pytest.mark.asyncio
async def test_merge_merchant_extra(db_session: AsyncSession):
    """merge_merchant_extra 应原子合并多个字段。"""
    service = KnowledgeGraphService()
    merchant = await _create_merchant(db_session)

    await service.merge_merchant_extra(
        merchant.id,
        {"brand_story": "始创于2020年", "cuisine_type": "川菜"},
        db_session,
    )

    story = await service.get_merchant_extra(merchant.id, "brand_story", db_session)
    cuisine = await service.get_merchant_extra(merchant.id, "cuisine_type", db_session)
    assert story == "始创于2020年"
    assert cuisine == "川菜"


@pytest.mark.asyncio
async def test_update_merchant_extra_rejects_unknown_key(db_session: AsyncSession):
    """更新未知 key 应抛出 ValidationError。"""
    service = KnowledgeGraphService()
    merchant = await _create_merchant(db_session)

    with pytest.raises(ValidationError):
        await service.update_merchant_extra(
            merchant.id, "unknown_dangerous_key", "hack", db_session
        )


@pytest.mark.asyncio
async def test_get_nonexistent_merchant_returns_none(db_session: AsyncSession):
    """查询不存在商家应返回 None。"""
    service = KnowledgeGraphService()
    result = await service.get_merchant_extra(uuid4(), "brand_story", db_session)
    assert result is None
