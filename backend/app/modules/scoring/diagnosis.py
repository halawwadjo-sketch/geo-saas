"""
诊断引擎 — DiagnosisEngine

读取最新 ScoreHistory，根据预设规则生成 DiagnosticIssue 列表。
跳过同一 dimension 已存在 open 状态的问题，避免重复写入。
"""
from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.diagnostic_issue import DiagnosticIssue, IssueSeverity, IssueStatus
from app.models.score_history import ScoreHistory

logger = logging.getLogger("app.scoring.diagnosis")

# 维度分数阈值（0-100 总分体系中，dimension_scores 里的原始比例 * 100 等效）
# service.py 中 total_score = visibility*40 + mention_rate_norm*30 + competitor_gap*30
# 但 dimension_scores 存储的是 0~1 的原始比例值，所以阈值用 0.3 对应百分比 30
_THRESHOLD = 0.3  # 原始维度分低于此值触发诊断

# 诊断规则：(dimension_key, score_key, severity, fix_suggestion)
_RULES: list[tuple[str, str, IssueSeverity, str]] = [
    (
        "visibility",
        "visibility",
        IssueSeverity.critical,
        "关键词覆盖不足，建议扩展 T1/T2 关键词",
    ),
    (
        "mention_rate",
        "mention_rate",
        IssueSeverity.high,
        "品牌出现频次低，建议优化信源品牌描述",
    ),
    (
        "competitor_gap",
        "competitor_gap",
        IssueSeverity.high,
        "落后竞品，建议分析竞品优势内容",
    ),
]


class DiagnosisEngine:
    """诊断引擎：基于最新评分生成诊断问题列表。"""

    async def run_diagnosis(
        self,
        client_id: UUID,
        session: AsyncSession,
    ) -> list[DiagnosticIssue]:
        """
        对指定客户执行诊断。

        步骤：
        1. 按每个引擎取最新一条 ScoreHistory
        2. 对三个维度检查阈值规则
        3. 跳过已存在 open 状态的同 dimension 问题
        4. 写入新 DiagnosticIssue，返回已写入列表
        """
        # 1. 查询所有引擎的最新评分（按 created_at 降序，每引擎取第一条）
        score_result = await session.execute(
            select(ScoreHistory)
            .where(ScoreHistory.client_id == client_id)
            .order_by(ScoreHistory.created_at.desc())
        )
        all_scores = score_result.scalars().all()

        if not all_scores:
            logger.info("run_diagnosis: 无评分记录 client_id=%s", client_id)
            return []

        # 每个引擎取最新一条
        latest_by_engine: dict[str, ScoreHistory] = {}
        for score in all_scores:
            if score.engine not in latest_by_engine:
                latest_by_engine[score.engine] = score

        # 2. 查询该客户已有的 open 状态诊断问题（按 dimension 聚合）
        open_result = await session.execute(
            select(DiagnosticIssue.dimension).where(
                DiagnosticIssue.client_id == client_id,
                DiagnosticIssue.status == IssueStatus.open,
            )
        )
        open_dimensions: set[str] = {row[0] for row in open_result.fetchall()}
        logger.info(
            "run_diagnosis: client_id=%s 已有 open 维度=%s",
            client_id,
            open_dimensions,
        )

        # 3. 遍历规则，生成诊断问题
        created_issues: list[DiagnosticIssue] = []

        for score in latest_by_engine.values():
            dimension_scores: dict = score.dimension_scores or {}

            for dimension, score_key, severity, fix_suggestion in _RULES:
                # 跳过已有 open 问题的维度
                if dimension in open_dimensions:
                    logger.debug(
                        "run_diagnosis: 跳过已存在 open 问题 dimension=%s",
                        dimension,
                    )
                    continue

                raw_score = dimension_scores.get(score_key)
                if raw_score is None:
                    continue

                if float(raw_score) < _THRESHOLD:
                    # 影响分数：以低于阈值的差距作为影响评估（0.0~1.0）
                    impact = round((_THRESHOLD - float(raw_score)) / _THRESHOLD, 4)

                    issue = DiagnosticIssue(
                        client_id=client_id,
                        dimension=dimension,
                        severity=severity,
                        impact_score=impact,
                        fix_suggestion=fix_suggestion,
                        status=IssueStatus.open,
                    )
                    session.add(issue)
                    await session.flush()
                    await session.refresh(issue)
                    created_issues.append(issue)

                    # 将新创建的维度加入已知集合，避免同一轮多引擎重复创建
                    open_dimensions.add(dimension)

                    logger.info(
                        "run_diagnosis: 写入诊断问题 dimension=%s severity=%s impact=%.4f",
                        dimension,
                        severity,
                        impact,
                    )

        logger.info(
            "run_diagnosis: client_id=%s 共创建 %d 条诊断问题",
            client_id,
            len(created_issues),
        )
        return created_issues
