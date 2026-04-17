"""采集 SLA 状态评估"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger("app.collector.sla")


class SLAStatus(str, Enum):
    """SLA 状态枚举。"""
    healthy = "healthy"      # 成功率 > 95%
    degraded = "degraded"    # 成功率 80%-95%
    critical = "critical"    # 成功率 50%-80%
    offline = "offline"      # 成功率 < 50%


@dataclass
class SLAMetrics:
    """SLA 指标数据。"""
    engine: str
    total: int
    success_count: int
    success_rate: float
    status: SLAStatus


class CollectionSLA:
    """采集 SLA 状态评估器。"""

    def get_status(self, success_rate: float) -> SLAStatus:
        """
        根据成功率返回 SLA 状态。

        > 0.95 → healthy
        0.80-0.95 → degraded
        0.50-0.80 → critical
        < 0.50 → offline
        """
        if success_rate > 0.95:
            return SLAStatus.healthy
        if success_rate >= 0.80:
            return SLAStatus.degraded
        if success_rate >= 0.50:
            return SLAStatus.critical
        return SLAStatus.offline

    def evaluate(self, engine: str, results: list[dict]) -> SLAMetrics:
        """
        评估引擎的 SLA 指标。

        results 每项含 `success: bool`，计算成功率并返回 SLAMetrics。
        """
        total = len(results)
        if total == 0:
            return SLAMetrics(
                engine=engine,
                total=0,
                success_count=0,
                success_rate=0.0,
                status=SLAStatus.offline,
            )

        success_count = sum(1 for r in results if r.get("success", False))
        success_rate = success_count / total
        status = self.get_status(success_rate)

        logger.info(
            "SLA 评估：engine=%s total=%d success=%d rate=%.3f status=%s",
            engine,
            total,
            success_count,
            success_rate,
            status.value,
        )

        return SLAMetrics(
            engine=engine,
            total=total,
            success_count=success_count,
            success_rate=success_rate,
            status=status,
        )

    def is_operational(self, engine: str, results: list[dict]) -> bool:
        """
        判断引擎是否可正常运行。

        status in (healthy, degraded) → True
        """
        metrics = self.evaluate(engine, results)
        return metrics.status in (SLAStatus.healthy, SLAStatus.degraded)


# 全局单例
collection_sla = CollectionSLA()
