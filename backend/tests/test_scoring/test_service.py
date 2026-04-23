"""
ScoringService.compute_scores 单元测试

构造假 CollectionResult 数据，验证评分计算后写入一条 ScoreHistory 记录。
使用 AsyncMock 替换数据库 session，无需真实 PostgreSQL。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.scoring.service import ScoringService


def _make_collection_result(
    client_id: uuid.UUID,
    engine: str,
    merchant_name: str,
    mention_count: int = 1,
) -> MagicMock:
    """
    构造假 CollectionResult，mentions 中包含指定次数的 merchant_name 提及。
    """
    mock = MagicMock()
    mock.client_id = client_id
    mock.engine = engine
    mock.mentions = [
        {
            "merchant_name": merchant_name,
            "position": i + 1,
            "context": f"测试上下文 {i}",
            "mention_type": "direct",
            "confidence": 0.9,
        }
        for i in range(mention_count)
    ]
    mock.created_at = datetime.now(tz=timezone.utc)
    return mock


def _make_client_mock(client_id: uuid.UUID, merchant_name: str) -> MagicMock:
    """构造假 Client ORM 对象。"""
    mock = MagicMock()
    mock.id = client_id
    merchant = MagicMock()
    merchant.name = merchant_name
    mock.merchant = merchant
    return mock


@pytest.mark.asyncio
async def test_compute_scores_writes_score_history(db_session):
    """
    验证 compute_scores 对每个引擎写入一条 ScoreHistory 记录。

    构造 3 条 CollectionResult（均有提及），
    期望 total_score > 0 并且 session.add 被调用了 2 次（doubao + tongyi 各一次）。
    """
    client_id = uuid.uuid4()
    merchant_name = "测试商家"

    # 构造假 Client
    fake_client = _make_client_mock(client_id, merchant_name)

    # 构造假 CollectionResult（doubao + tongyi 各 3 条）
    fake_results_doubao = [
        _make_collection_result(client_id, "doubao", merchant_name, mention_count=2)
        for _ in range(3)
    ]
    fake_results_tongyi = [
        _make_collection_result(client_id, "tongyi", merchant_name, mention_count=1)
        for _ in range(3)
    ]

    # 配置 session.execute 的返回顺序：
    # 第 1 次调用 → 返回 Client
    # 第 2 次调用 → 返回空竞品列表
    # 第 3 次调用（doubao）→ 返回 doubao 采集结果
    # 第 4 次调用（tongyi）→ 返回 tongyi 采集结果
    def make_scalars_result(items):
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = items
        result.scalars.return_value = scalars_mock
        result.scalar_one_or_none.return_value = fake_client
        return result

    client_result = MagicMock()
    client_result.scalar_one_or_none.return_value = fake_client

    competitor_result = make_scalars_result([])
    doubao_result = make_scalars_result(fake_results_doubao)
    tongyi_result = make_scalars_result(fake_results_tongyi)

    db_session.execute = AsyncMock(
        side_effect=[
            client_result,
            competitor_result,
            doubao_result,
            tongyi_result,
        ]
    )
    # flush / refresh 不返回值
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    service = ScoringService()
    records = await service.compute_scores(client_id=client_id, session=db_session)

    # 期望每个引擎各写入一条
    assert len(records) == 2
    # session.add 被调用了 2 次
    assert db_session.add.call_count == 2
    # 两条记录的 engine 不同
    engines = {r.engine for r in records}
    assert engines == {"doubao", "tongyi"}
    # 有提及，total_score 必须 > 0
    for rec in records:
        assert rec.total_score > 0


@pytest.mark.asyncio
async def test_compute_scores_zero_when_no_results(db_session):
    """
    采集结果为空时，total_score 应为 0.0。
    """
    client_id = uuid.uuid4()
    merchant_name = "无数据商家"

    fake_client = _make_client_mock(client_id, merchant_name)

    client_result = MagicMock()
    client_result.scalar_one_or_none.return_value = fake_client

    empty_competitor = MagicMock()
    empty_competitor.scalars.return_value.all.return_value = []

    empty_results = MagicMock()
    empty_results.scalars.return_value.all.return_value = []

    db_session.execute = AsyncMock(
        side_effect=[
            client_result,
            empty_competitor,
            empty_results,   # doubao 空
            empty_results,   # tongyi 空
        ]
    )
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    service = ScoringService()
    records = await service.compute_scores(client_id=client_id, session=db_session)

    assert len(records) == 2
    for rec in records:
        assert rec.total_score == 0.0


@pytest.mark.asyncio
async def test_compute_scores_returns_empty_when_client_not_found(db_session):
    """
    客户不存在时，compute_scores 应返回空列表。
    """
    client_id = uuid.uuid4()

    client_result = MagicMock()
    client_result.scalar_one_or_none.return_value = None

    db_session.execute = AsyncMock(return_value=client_result)

    service = ScoringService()
    records = await service.compute_scores(client_id=client_id, session=db_session)

    assert records == []
    # 没有客户，不应调用 session.add
    db_session.add.assert_not_called()
