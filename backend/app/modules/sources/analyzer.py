"""来源分析器 — 协调多个采集器"""
from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sources.amap import AmapCollector
from app.modules.sources.base import SourceCollector, SourceData, SourcePlatform
from app.modules.sources.dianping import DianpingCollector

logger = logging.getLogger("app.sources.analyzer")


class SourceAnalyzer:
    def __init__(self) -> None:
        self._collectors: list[SourceCollector] = [
            DianpingCollector(),
            AmapCollector(),
        ]

    async def analyze_sources(
        self,
        urls: list[str],
        merchant_id: UUID,
        session: AsyncSession,
    ) -> list[SourceData]:
        """并发采集所有 URL，成功结果写入知识图谱。"""
        tasks = []
        for url in urls:
            collector = await self._find_collector(url)
            if collector:
                tasks.append(collector.collect(url))

        if not tasks:
            return []

        results = await asyncio.gather(*tasks, return_exceptions=True)

        success_data = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("来源采集异常：%s", result)
                continue
            if result.success:
                success_data.append(result)
                await self._save_to_knowledge_graph(merchant_id, result, session)

        return success_data

    async def _find_collector(self, url: str) -> SourceCollector | None:
        for c in self._collectors:
            if await c.can_handle(url):
                return c
        return None

    def detect_platform(self, url: str) -> SourcePlatform:
        """从 URL 识别平台"""
        if "dianping.com" in url:
            return SourcePlatform.dianping
        if "amap.com" in url or "gaode.com" in url:
            return SourcePlatform.amap
        if "meituan.com" in url:
            return SourcePlatform.meituan
        if "map.baidu.com" in url:
            return SourcePlatform.baidu_map
        return SourcePlatform.unknown

    async def _save_to_knowledge_graph(
        self,
        merchant_id: UUID,
        data: SourceData,
        session: AsyncSession,
    ) -> None:
        """将 SourceData 映射到 MerchantExtraSchema 字段并保存"""
        from app.core.knowledge_graph import MerchantExtraSchema, knowledge_graph  # noqa: PLC0415

        # 只写 MerchantExtraSchema 允许的字段
        kg_data: dict[str, Any] = {}
        if data.price_per_person is not None:
            kg_data["avg_price"] = data.price_per_person
        if data.tags:
            kg_data["special_services"] = data.tags[:5]
        if data.top_keywords:
            kg_data["seo_keywords"] = data.top_keywords[:10]

        if kg_data:
            try:
                await knowledge_graph.merge_merchant_extra(merchant_id, kg_data, session)
            except Exception as exc:
                logger.warning(
                    "知识图谱写入失败：merchant_id=%s error=%s", merchant_id, exc
                )


source_analyzer = SourceAnalyzer()
