"""
报告数据聚合器 — 从多个模型中汇总客户周维度数据

聚合范围：
- CollectionResult: 采集总量、提及率、质量通过率、关键词表现
- ScoreHistory: 各引擎评分与趋势（本周 vs 上周）
- DiagnosticIssue: 未解决诊断问题 TOP N
- GeneratedContent: 内容生成数量
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collection_result import CollectionResult
from app.models.diagnostic_issue import DiagnosticIssue, IssueStatus
from app.models.generated_content import GeneratedContent
from app.models.keyword import Keyword
from app.models.score_history import ScoreHistory


class ReportAggregator:
    """
    周报数据聚合器。

    使用方式：
        data = await ReportAggregator.aggregate_weekly(client_id, session)
    """

    @staticmethod
    async def aggregate_weekly(
        client_id: UUID,
        session: AsyncSession,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        """
        聚合指定客户一周维度的报告数据。

        参数：
        - client_id: 客户 UUID
        - session: 数据库 AsyncSession
        - end_date: 周期结束日期（默认为今天）

        返回：
        - 包含 period / summary / scores / top_issues / keyword_breakdown 的字典
        """
        if end_date is None:
            end_date = datetime.now(tz=timezone.utc).date()

        start_date = end_date - timedelta(days=7)

        # 转换为带时区的 datetime，用于数据库查询
        start_dt = datetime(
            start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc
        )
        end_dt = datetime(
            end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=timezone.utc
        )

        # 上周区间（用于评分趋势对比）
        prev_end_dt = start_dt
        prev_start_dt = start_dt - timedelta(days=7)

        # 并行查询各聚合指标
        summary = await ReportAggregator._aggregate_summary(
            client_id, session, start_dt, end_dt
        )
        scores = await ReportAggregator._aggregate_scores(
            client_id, session, start_dt, end_dt, prev_start_dt, prev_end_dt
        )
        top_issues = await ReportAggregator._aggregate_top_issues(client_id, session)
        keyword_breakdown = await ReportAggregator._aggregate_keyword_breakdown(
            client_id, session, start_dt, end_dt
        )

        return {
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
            },
            "summary": summary,
            "scores": scores,
            "top_issues": top_issues,
            "keyword_breakdown": keyword_breakdown,
        }

    # ─── 内部聚合方法 ──────────────────────────────────────────────────────────

    @staticmethod
    async def _aggregate_summary(
        client_id: UUID,
        session: AsyncSession,
        start_dt: datetime,
        end_dt: datetime,
    ) -> dict[str, Any]:
        """聚合概览指标：采集总量、提及率、质量通过率、诊断问题数、内容生成数。"""

        # 查询本周 CollectionResult 列表（只取需要的字段）
        stmt = select(
            CollectionResult.mentions,
            CollectionResult.quality_check_passed,
        ).where(
            CollectionResult.client_id == client_id,
            CollectionResult.created_at >= start_dt,
            CollectionResult.created_at <= end_dt,
        )
        result = await session.execute(stmt)
        rows = result.all()

        total_collections = len(rows)
        collections_with_mentions = sum(
            1 for row in rows if row.mentions and len(row.mentions) > 0
        )
        quality_passed = sum(1 for row in rows if row.quality_check_passed)

        mention_rate = (
            round(collections_with_mentions / total_collections, 4)
            if total_collections > 0
            else 0.0
        )
        quality_pass_rate = (
            round(quality_passed / total_collections, 4)
            if total_collections > 0
            else 0.0
        )

        # 查询未解决诊断问题数
        issues_stmt = select(func.count(DiagnosticIssue.id)).where(
            DiagnosticIssue.client_id == client_id,
            DiagnosticIssue.status == IssueStatus.open,
        )
        issues_result = await session.execute(issues_stmt)
        total_diagnoses_open = issues_result.scalar_one() or 0

        # 查询本周生成内容数
        contents_stmt = select(func.count(GeneratedContent.id)).where(
            GeneratedContent.client_id == client_id,
            GeneratedContent.created_at >= start_dt,
            GeneratedContent.created_at <= end_dt,
        )
        contents_result = await session.execute(contents_stmt)
        contents_generated = contents_result.scalar_one() or 0

        return {
            "total_collections": total_collections,
            "collections_with_mentions": collections_with_mentions,
            "mention_rate": mention_rate,
            "quality_pass_rate": quality_pass_rate,
            "total_diagnoses_open": int(total_diagnoses_open),
            "contents_generated": int(contents_generated),
        }

    @staticmethod
    async def _aggregate_scores(
        client_id: UUID,
        session: AsyncSession,
        start_dt: datetime,
        end_dt: datetime,
        prev_start_dt: datetime,
        prev_end_dt: datetime,
    ) -> list[dict[str, Any]]:
        """
        聚合各引擎评分，计算本周最新分与上周最新分的趋势。

        趋势判定：delta > 0.5 → up；delta < -0.5 → down；其余 → flat。
        """

        # 本周各引擎最新评分（取每个 engine 最新一条）
        this_week_stmt = select(ScoreHistory).where(
            ScoreHistory.client_id == client_id,
            ScoreHistory.created_at >= start_dt,
            ScoreHistory.created_at <= end_dt,
        ).order_by(ScoreHistory.engine, ScoreHistory.created_at.desc())
        this_week_result = await session.execute(this_week_stmt)
        this_week_rows = this_week_result.scalars().all()

        # 上周各引擎最新评分
        prev_week_stmt = select(ScoreHistory).where(
            ScoreHistory.client_id == client_id,
            ScoreHistory.created_at >= prev_start_dt,
            ScoreHistory.created_at < prev_end_dt,
        ).order_by(ScoreHistory.engine, ScoreHistory.created_at.desc())
        prev_week_result = await session.execute(prev_week_stmt)
        prev_week_rows = prev_week_result.scalars().all()

        # 按引擎分组，取最新一条
        this_week_by_engine: dict[str, float] = {}
        for row in this_week_rows:
            if row.engine not in this_week_by_engine:
                this_week_by_engine[row.engine] = row.total_score

        prev_week_by_engine: dict[str, float] = {}
        for row in prev_week_rows:
            if row.engine not in prev_week_by_engine:
                prev_week_by_engine[row.engine] = row.total_score

        scores: list[dict[str, Any]] = []
        for engine, latest_total in sorted(this_week_by_engine.items()):
            prev_score = prev_week_by_engine.get(engine)
            if prev_score is not None:
                delta = round(latest_total - prev_score, 2)
                if delta > 0.5:
                    trend = "up"
                elif delta < -0.5:
                    trend = "down"
                else:
                    trend = "flat"
            else:
                delta = 0.0
                trend = "flat"

            scores.append(
                {
                    "engine": engine,
                    "latest_total": round(latest_total, 2),
                    "trend": trend,
                    "delta": delta,
                }
            )

        return scores

    @staticmethod
    async def _aggregate_top_issues(
        client_id: UUID,
        session: AsyncSession,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """查询未解决诊断问题 TOP N（按 impact_score 降序）。"""

        stmt = (
            select(
                DiagnosticIssue.dimension,
                DiagnosticIssue.severity,
                DiagnosticIssue.fix_suggestion,
                DiagnosticIssue.impact_score,
            )
            .where(
                DiagnosticIssue.client_id == client_id,
                DiagnosticIssue.status == IssueStatus.open,
            )
            .order_by(DiagnosticIssue.impact_score.desc())
            .limit(limit)
        )
        result = await session.execute(stmt)
        rows = result.all()

        return [
            {
                "dimension": row.dimension,
                "severity": row.severity.value if hasattr(row.severity, "value") else row.severity,
                "fix_suggestion": row.fix_suggestion or "",
            }
            for row in rows
        ]

    @staticmethod
    async def _aggregate_keyword_breakdown(
        client_id: UUID,
        session: AsyncSession,
        start_dt: datetime,
        end_dt: datetime,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        统计本周各关键词在各引擎的提及情况（TOP N 按提及次数降序）。
        """

        # 查询本周所有采集结果（含 keyword_id、engine、mentions）
        stmt = select(
            CollectionResult.keyword_id,
            CollectionResult.engine,
            CollectionResult.mentions,
        ).where(
            CollectionResult.client_id == client_id,
            CollectionResult.created_at >= start_dt,
            CollectionResult.created_at <= end_dt,
        )
        result = await session.execute(stmt)
        rows = result.all()

        # 聚合：keyword_id -> {mentions: int, engines: set}
        keyword_stats: dict[UUID, dict[str, Any]] = defaultdict(
            lambda: {"mentions": 0, "engines": set()}
        )
        for row in rows:
            mention_count = len(row.mentions) if row.mentions else 0
            keyword_stats[row.keyword_id]["mentions"] += mention_count
            if mention_count > 0:
                keyword_stats[row.keyword_id]["engines"].add(row.engine)

        if not keyword_stats:
            return []

        # 批量查询关键词文本
        keyword_ids = list(keyword_stats.keys())
        kw_stmt = select(Keyword.id, Keyword.keyword).where(
            Keyword.id.in_(keyword_ids)
        )
        kw_result = await session.execute(kw_stmt)
        kw_map: dict[UUID, str] = {row.id: row.keyword for row in kw_result.all()}

        # 构建最终结果，按提及次数降序，最多取 limit 条
        breakdown = [
            {
                "keyword": kw_map.get(kw_id, str(kw_id)),
                "mentions": stats["mentions"],
                "engines": sorted(stats["engines"]),
            }
            for kw_id, stats in keyword_stats.items()
        ]
        breakdown.sort(key=lambda x: x["mentions"], reverse=True)

        return breakdown[:limit]
