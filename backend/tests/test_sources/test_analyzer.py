"""来源分析器测试"""
from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.sources.amap import AmapCollector
from app.modules.sources.analyzer import SourceAnalyzer
from app.modules.sources.base import SourcePlatform
from app.modules.sources.dianping import DianpingCollector


def test_detect_platform_dianping():
    analyzer = SourceAnalyzer()
    assert analyzer.detect_platform("https://www.dianping.com/shop/123") == SourcePlatform.dianping


def test_detect_platform_amap():
    analyzer = SourceAnalyzer()
    assert analyzer.detect_platform("https://www.amap.com/place/123") == SourcePlatform.amap


def test_detect_platform_gaode():
    analyzer = SourceAnalyzer()
    assert analyzer.detect_platform("https://gaode.com/place/456") == SourcePlatform.amap


def test_detect_platform_unknown():
    analyzer = SourceAnalyzer()
    assert analyzer.detect_platform("https://example.com/page") == SourcePlatform.unknown


@pytest.mark.asyncio
async def test_can_handle_dianping():
    collector = DianpingCollector()
    assert await collector.can_handle("https://www.dianping.com/shop/123") is True
    assert await collector.can_handle("https://www.amap.com/place/123") is False


@pytest.mark.asyncio
async def test_can_handle_amap():
    collector = AmapCollector()
    assert await collector.can_handle("https://www.amap.com/place/123") is True
    assert await collector.can_handle("https://gaode.com/place/456") is True
    assert await collector.can_handle("https://www.dianping.com/shop/123") is False


@pytest.mark.asyncio
async def test_analyze_sources_empty_urls():
    """空 URL 列表返回空列表，不应报错。"""
    analyzer = SourceAnalyzer()
    mock_session = MagicMock()
    result = await analyzer.analyze_sources(
        [], merchant_id=uuid.uuid4(), session=mock_session
    )
    assert result == []
