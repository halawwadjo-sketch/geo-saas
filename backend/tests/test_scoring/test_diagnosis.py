"""
DiagnosisEngine.run_diagnosis 单元测试

构造低分 ScoreHistory，验证诊断规则触发并写入 DiagnosticIssue。
使用 AsyncMock 替换数据库 session，无需真实 PostgreSQL。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, call

import pytest

from app.models.diagnostic_issue import IssueSeverity, IssueStatus
from app.modules.scoring.diagnosis import DiagnosisEngine, _THRESHOLD


def _make_score_history(
    client_id: uuid.UUID,
    engine: str = "doubao",
    visibility: float = 0.1,
    mention_rate: float = 0.1,
    competitor_gap: float = 0.1,
) -> MagicMock:
    """
    构造假 ScoreHistory，dimension_scores 包含三个维度的原始比例值。
    """
    mock = MagicMock()
    mock.client_id = client_id
    mock.engine = engine
    mock.total_score = (visibility * 40 + mention_rate * 30 + competitor_gap * 30)
    mock.dimension_scores = {
        "visibility": visibility,
        "mention_rate": mention_rate,
        "mention_rate_normalized": min(mention_rate / 3.0, 1.0),
        "competitor_gap": competitor_gap,
    }
    mock.created_at = datetime.now(tz=timezone.utc)
    return mock


@pytest.mark.asyncio
async def test_run_diagnosis_all_low_scores_creates_three_issues(db_session):
    """
    三个维度均低于阈值时，应创建 3 条 DiagnosticIssue。

    visibility < 0.3 → critical
    mention_rate < 0.3 → high
    competitor_gap < 0.3 → high
    """
    client_id = uuid.uuid4()

    # 构造一条低分 ScoreHistory
    score = _make_score_history(
        client_id,
        engine="doubao",
        visibility=0.1,
        mention_rate=0.1,
        competitor_gap=0.1,
    )

    # execute 第一次返回 ScoreHistory 列表
    scores_result = MagicMock()
    scores_result.scalars.return_value.all.return_value = [score]

    # execute 第二次返回空 open_dimensions
    open_result = MagicMock()
    open_result.fetchall.return_value = []

    db_session.execute = AsyncMock(side_effect=[scores_result, open_result])
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    engine = DiagnosisEngine()
    issues = await engine.run_diagnosis(client_id=client_id, session=db_session)

    assert len(issues) == 3
    # session.add 被调用了 3 次
    assert db_session.add.call_count == 3

    # 验证维度和严重级别
    dimensions = {i.dimension for i in issues}
    assert dimensions == {"visibility", "mention_rate", "competitor_gap"}

    severity_by_dim = {i.dimension: i.severity for i in issues}
    assert severity_by_dim["visibility"] == IssueSeverity.critical
    assert severity_by_dim["mention_rate"] == IssueSeverity.high
    assert severity_by_dim["competitor_gap"] == IssueSeverity.high


@pytest.mark.asyncio
async def test_run_diagnosis_skips_existing_open_dimension(db_session):
    """
    已存在 open 状态的 dimension 不应再次创建 DiagnosticIssue。

    visibility 已有 open 问题 → 只应创建 mention_rate 和 competitor_gap 两条。
    """
    client_id = uuid.uuid4()

    score = _make_score_history(
        client_id,
        engine="doubao",
        visibility=0.1,
        mention_rate=0.1,
        competitor_gap=0.1,
    )

    scores_result = MagicMock()
    scores_result.scalars.return_value.all.return_value = [score]

    # visibility 已有 open 问题
    open_result = MagicMock()
    open_result.fetchall.return_value = [("visibility",)]

    db_session.execute = AsyncMock(side_effect=[scores_result, open_result])
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    engine_obj = DiagnosisEngine()
    issues = await engine_obj.run_diagnosis(client_id=client_id, session=db_session)

    # 只触发 2 条（mention_rate + competitor_gap）
    assert len(issues) == 2
    dimensions = {i.dimension for i in issues}
    assert "visibility" not in dimensions
    assert dimensions == {"mention_rate", "competitor_gap"}


@pytest.mark.asyncio
async def test_run_diagnosis_no_issues_when_scores_above_threshold(db_session):
    """
    三个维度均高于阈值时，不应创建任何 DiagnosticIssue。
    """
    client_id = uuid.uuid4()

    score = _make_score_history(
        client_id,
        engine="doubao",
        visibility=0.8,
        mention_rate=0.7,
        competitor_gap=0.6,
    )

    scores_result = MagicMock()
    scores_result.scalars.return_value.all.return_value = [score]

    open_result = MagicMock()
    open_result.fetchall.return_value = []

    db_session.execute = AsyncMock(side_effect=[scores_result, open_result])
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    engine_obj = DiagnosisEngine()
    issues = await engine_obj.run_diagnosis(client_id=client_id, session=db_session)

    assert issues == []
    db_session.add.assert_not_called()


@pytest.mark.asyncio
async def test_run_diagnosis_returns_empty_when_no_score_history(db_session):
    """
    无 ScoreHistory 时，run_diagnosis 应返回空列表。
    """
    client_id = uuid.uuid4()

    scores_result = MagicMock()
    scores_result.scalars.return_value.all.return_value = []

    db_session.execute = AsyncMock(return_value=scores_result)

    engine_obj = DiagnosisEngine()
    issues = await engine_obj.run_diagnosis(client_id=client_id, session=db_session)

    assert issues == []


@pytest.mark.asyncio
async def test_run_diagnosis_impact_score_calculation(db_session):
    """
    验证 impact_score 计算正确：(threshold - raw_score) / threshold。
    """
    client_id = uuid.uuid4()
    visibility_score = 0.0  # 极端低分

    score = _make_score_history(
        client_id,
        engine="doubao",
        visibility=visibility_score,
        mention_rate=0.8,  # 高于阈值，不触发
        competitor_gap=0.9,  # 高于阈值，不触发
    )

    scores_result = MagicMock()
    scores_result.scalars.return_value.all.return_value = [score]

    open_result = MagicMock()
    open_result.fetchall.return_value = []

    db_session.execute = AsyncMock(side_effect=[scores_result, open_result])
    db_session.flush = AsyncMock()
    db_session.refresh = AsyncMock()

    engine_obj = DiagnosisEngine()
    issues = await engine_obj.run_diagnosis(client_id=client_id, session=db_session)

    assert len(issues) == 1
    issue = issues[0]
    assert issue.dimension == "visibility"
    # impact = (0.3 - 0.0) / 0.3 = 1.0
    expected_impact = round((_THRESHOLD - visibility_score) / _THRESHOLD, 4)
    assert issue.impact_score == expected_impact
