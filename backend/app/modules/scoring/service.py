"""
评分服务 — ScoringService

按客户和引擎计算三维度 GEO 评分，写入 score_history 表。

维度定义：
- visibility    (权重 40%): 被提及的采集结果数 / 总采集数
- mention_rate  (权重 30%): 平均每次采集被提及次数（总提及次数 / 总采集数）
- competitor_gap(权重 30%): 客户提及总数 / 竞品平均提及总数（归一化到 0-1）

时间窗口：最近 7 天的 collection_results。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.collection_result import CollectionResult
from app.models.competitor import Competitor
from app.models.score_history import ScoreHistory

logger = logging.getLogger("app.scoring.service")

# 各维度权重
_WEIGHT_VISIBILITY = 40.0
_WEIGHT_MENTION_RATE = 30.0
_WEIGHT_COMPETITOR_GAP = 30.0

# 采集样本量置信度阈值
_CONFIDENCE_LOW_MAX = 5       # 小于 5 条 → low
_CONFIDENCE_MEDIUM_MAX = 20   # 5~20 条   → medium（>20 → high）

# 时间窗口：天数
_WINDOW_DAYS = 7

# 支持的引擎列表
_ENGINES = ["doubao", "tongyi"]


def _confidence_level(sample_count: int) -> str:
    """根据样本量返回置信度字符串。"""
    if sample_count < _CONFIDENCE_LOW_MAX:
        return "low"
    if sample_count <= _CONFIDENCE_MEDIUM_MAX:
        return "medium"
    return "high"


def _count_client_mentions(mentions: list[dict], merchant_name: str) -> int:
    """
    统计 mentions 列表中属于该商家的提及次数。

    mentions 元素格式：{merchant_name, position, context, mention_type, confidence}
    """
    if not mentions or not merchant_name:
        return 0
    name_lower = merchant_name.lower()
    return sum(
        1 for m in mentions
        if isinstance(m, dict) and m.get("merchant_name", "").lower() == name_lower
    )


def _compute_visibility(results: list[CollectionResult], merchant_name: str) -> float:
    """
    可见度 = 有提及的采集结果数 / 总采集结果数。

    有提及：mentions 中存在 merchant_name 匹配的条目。
    """
    if not results:
        return 0.0
    mentioned_count = sum(
        1 for r in results
        if _count_client_mentions(r.mentions, merchant_name) > 0
    )
    return mentioned_count / len(results)


def _compute_mention_rate(results: list[CollectionResult], merchant_name: str) -> float:
    """
    提及频率 = 总提及次数 / 总采集结果数（平均每次采集被提及多少次）。
    """
    if not results:
        return 0.0
    total_mentions = sum(
        _count_client_mentions(r.mentions, merchant_name) for r in results
    )
    return total_mentions / len(results)


def _compute_competitor_gap(
    results: list[CollectionResult],
    merchant_name: str,
    competitor_names: list[str],
) -> float:
    """
    竞品差距比 = 客户提及总数 / 竞品平均提及总数。

    - 无竞品时返回 1.0（平手）。
    - 归一化到 [0, 2]（>1 领先，<1 落后），然后归一化到 [0, 1]：ratio / 2。
    - 上限截断为 1.0（最多满分），避免极端值。
    """
    if not results:
        return 0.0

    # 客户自身总提及次数
    client_total = sum(
        _count_client_mentions(r.mentions, merchant_name) for r in results
    )

    if not competitor_names:
        # 无竞品数据，返回 1.0（平手，视作中等表现）
        return 1.0

    # 各竞品总提及次数
    competitor_totals = [
        sum(_count_client_mentions(r.mentions, name) for r in results)
        for name in competitor_names
    ]
    avg_competitor = sum(competitor_totals) / len(competitor_totals)

    if avg_competitor == 0:
        # 竞品均未被提及 → 客户领先，满分
        return 1.0

    # ratio: 客户 / 竞品均值，>1 领先，<1 落后
    ratio = client_total / avg_competitor
    # 归一化：ratio / 2，上限为 1.0
    return min(ratio / 2.0, 1.0)


def _build_score_record(
    client_id: UUID,
    engine: str,
    merchant_name: str,
    results: list[CollectionResult],
    competitor_names: list[str],
) -> ScoreHistory:
    """
    根据采集结果计算三维度得分，构造 ScoreHistory 对象（不写库）。
    """
    sample_count = len(results)
    conf = _confidence_level(sample_count)

    # 三维度原始分（均在 0.0~1.0 范围）
    visibility = _compute_visibility(results, merchant_name)
    mention_rate_raw = _compute_mention_rate(results, merchant_name)

    # mention_rate 归一化：最大期望 3 次/结果，超过视为满分
    mention_rate_normalized = min(mention_rate_raw / 3.0, 1.0)

    competitor_gap = _compute_competitor_gap(results, merchant_name, competitor_names)

    # 总分 = 各维度 * 权重（满分 100）
    total_score = (
        visibility * _WEIGHT_VISIBILITY
        + mention_rate_normalized * _WEIGHT_MENTION_RATE
        + competitor_gap * _WEIGHT_COMPETITOR_GAP
    )

    dimension_scores = {
        "visibility": round(visibility, 4),
        "mention_rate": round(mention_rate_raw, 4),
        "mention_rate_normalized": round(mention_rate_normalized, 4),
        "competitor_gap": round(competitor_gap, 4),
    }

    confidence_levels = {
        "visibility": conf,
        "mention_rate": conf,
        "competitor_gap": conf,
        "overall": conf,
        "sample_count": sample_count,
    }

    record = ScoreHistory(
        client_id=client_id,
        engine=engine,
        total_score=round(total_score, 2),
        dimension_scores=dimension_scores,
        confidence_levels=confidence_levels,
        raw_score=round(total_score, 2),
        smoothed_score=None,  # 平滑由后续步骤处理
    )
    return record


class ScoringService:
    """评分服务：按引擎计算客户最近 7 天的 GEO 评分并写入数据库。"""

    async def compute_scores(
        self,
        client_id: UUID,
        session: AsyncSession,
    ) -> list[ScoreHistory]:
        """
        计算该客户所有引擎的评分，写入 score_history 表，返回写入的记录列表。

        步骤：
        1. 读取商家名称（用于 mentions 匹配）
        2. 读取竞品名称列表
        3. 按引擎过滤最近 7 天 collection_results
        4. 计算三维度得分
        5. 写入 ScoreHistory
        """
        from sqlalchemy.orm import selectinload

        from app.models.client import Client

        # 1. 读取客户及商家信息
        client_result = await session.execute(
            select(Client)
            .options(selectinload(Client.merchant))
            .where(Client.id == client_id)
        )
        client = client_result.scalar_one_or_none()
        if client is None:
            logger.error("compute_scores: 客户不存在 client_id=%s", client_id)
            return []

        merchant_name: str = client.merchant.name if client.merchant else ""
        logger.info(
            "compute_scores: client_id=%s merchant_name=%r",
            client_id,
            merchant_name,
        )

        # 2. 读取竞品名称列表
        competitor_result = await session.execute(
            select(Competitor).where(Competitor.client_id == client_id)
        )
        competitors = competitor_result.scalars().all()
        competitor_names = [c.competitor_name for c in competitors]

        # 3. 时间窗口：最近 7 天
        since = datetime.now(tz=timezone.utc) - timedelta(days=_WINDOW_DAYS)

        records: list[ScoreHistory] = []

        for engine in _ENGINES:
            # 按引擎查询最近 7 天的采集结果
            cr_result = await session.execute(
                select(CollectionResult).where(
                    CollectionResult.client_id == client_id,
                    CollectionResult.engine == engine,
                    CollectionResult.created_at >= since,
                )
            )
            results = cr_result.scalars().all()

            logger.info(
                "compute_scores: engine=%s sample_count=%d",
                engine,
                len(results),
            )

            # 4. 构造评分记录
            score_record = _build_score_record(
                client_id=client_id,
                engine=engine,
                merchant_name=merchant_name,
                results=list(results),
                competitor_names=competitor_names,
            )

            # 5. 写入数据库
            session.add(score_record)
            await session.flush()
            await session.refresh(score_record)
            records.append(score_record)

            logger.info(
                "compute_scores: 评分已写入 engine=%s total_score=%.2f",
                engine,
                score_record.total_score,
            )

        return records
