"""采集策略单元测试"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.modules.collector.strategy import (
    CollectionTier,
    classify_keyword,
    get_collection_frequency,
    should_collect,
)


def test_t1_classification():
    assert classify_keyword("附近火锅店推荐") == CollectionTier.T1


def test_t2_classification():
    assert classify_keyword("XX餐厅地址电话") == CollectionTier.T2


def test_t3_classification():
    assert classify_keyword("火锅的历史起源") == CollectionTier.T3


def test_should_collect_never_collected():
    assert should_collect("测试词", None) is True


def test_should_collect_just_collected():
    now = datetime.now(tz=timezone.utc)
    assert should_collect("附近推荐", now, CollectionTier.T1) is False


def test_should_collect_expired():
    old = datetime.now(tz=timezone.utc) - timedelta(days=2)
    assert should_collect("附近推荐", old, CollectionTier.T1) is True


def test_t3_frequency_is_3_days():
    assert get_collection_frequency("火锅历史") == 3


def test_t1_frequency_is_1_day():
    assert get_collection_frequency("附近好吃的推荐") == 1
