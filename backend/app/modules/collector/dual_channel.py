"""
双通道采集适配器

同时查询豆包和通义千问，互为备份。
"""

from __future__ import annotations

import asyncio
import logging

from app.modules.collector.base import RawSearchResult
from app.modules.collector.doubao import DoubaoAdapter
from app.modules.collector.tongyi import TongyiAdapter

logger = logging.getLogger("app.collector.dual_channel")


class DualChannelAdapter:
    """
    双通道采集：同时查询豆包和通义。

    策略：
    - 默认两个引擎都查询（获取双引擎数据）
    - 单引擎失败时记录但不中断
    - 返回成功的结果列表
    """

    def __init__(self) -> None:
        self.doubao = DoubaoAdapter()
        self.tongyi = TongyiAdapter()

    def _get_adapter(self, engine: str) -> DoubaoAdapter | TongyiAdapter:
        """根据引擎名获取对应适配器。"""
        if engine == "doubao":
            return self.doubao
        if engine == "tongyi":
            return self.tongyi
        raise ValueError(f"未知引擎: {engine}，仅支持 'doubao' 和 'tongyi'")

    async def query_all(
        self,
        keyword: str,
        location: str | None = None,
    ) -> list[RawSearchResult]:
        """
        并发查询两个引擎，返回所有成功结果。

        即使某个引擎失败，也会返回另一个引擎的结果。
        两个都失败时返回空列表。
        """
        tasks = [
            self.doubao.query(keyword, location),
            self.tongyi.query(keyword, location),
        ]

        results: list[RawSearchResult] = []
        completed = await asyncio.gather(*tasks, return_exceptions=True)

        for item in completed:
            if isinstance(item, Exception):
                logger.error("采集异常: %s", item)
                continue
            if isinstance(item, RawSearchResult):
                if item.success:
                    results.append(item)
                else:
                    logger.warning(
                        "引擎 %s 采集失败: %s",
                        item.engine,
                        item.error_message,
                    )

        if not results:
            logger.error("双通道采集全部失败 keyword=%s", keyword)

        return results

    async def query_single(
        self,
        engine: str,
        keyword: str,
        location: str | None = None,
    ) -> RawSearchResult:
        """查询单个引擎。"""
        adapter = self._get_adapter(engine)
        return await adapter.query(keyword, location)
