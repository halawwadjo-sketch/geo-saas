"""
采集策略 — 基于关键词意图分层的采集频率

T1（交易意图词）：每日采集 — "推荐"、"好吃吗"、"哪里"、"怎么样"
T2（导航意图词）：每日采集 — "地址"、"电话"、"营业时间"、"在哪"
T3（信息意图词）：每3天采集 — 不含以上特征词的词
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum


class CollectionTier(str, Enum):
    T1 = "T1"
    T2 = "T2"
    T3 = "T3"


TIER_FREQUENCIES: dict[CollectionTier, int] = {
    CollectionTier.T1: 1,
    CollectionTier.T2: 1,
    CollectionTier.T3: 3,
}

# T1 特征词（交易意图）
T1_KEYWORDS = ["推荐", "好吃", "哪里", "怎么样", "值得", "附近", "周边", "好不好", "评价", "口碑"]
# T2 特征词（导航意图）
T2_KEYWORDS = ["地址", "电话", "营业时间", "在哪", "怎么走", "预约", "订位", "联系"]


def classify_keyword(keyword: str) -> CollectionTier:
    """基于关键词内容判断采集层级。T1>T2>T3"""
    for kw in T1_KEYWORDS:
        if kw in keyword:
            return CollectionTier.T1
    for kw in T2_KEYWORDS:
        if kw in keyword:
            return CollectionTier.T2
    return CollectionTier.T3


def should_collect(
    keyword: str,
    last_collected_at: datetime | None,
    tier: CollectionTier | None = None,
) -> bool:
    """基于上次采集时间和层级决定是否需要采集。"""
    if last_collected_at is None:
        return True
    if tier is None:
        tier = classify_keyword(keyword)
    freq_days = TIER_FREQUENCIES[tier]
    now = datetime.now(tz=timezone.utc)
    # last_collected_at 可能没有 tz，统一处理
    if last_collected_at.tzinfo is None:
        last_collected_at = last_collected_at.replace(tzinfo=timezone.utc)
    return (now - last_collected_at) >= timedelta(days=freq_days)


def get_collection_frequency(keyword: str) -> int:
    """返回采集间隔天数。"""
    tier = classify_keyword(keyword)
    return TIER_FREQUENCIES[tier]
