"""
成本控制器 — 限额保护 + 用量记录

每日限额（每客户）：
- LLM 调用：50 次/天
- Playwright 采集：200 次/天

达到限额时拒绝操作并记录日志。
"""
from __future__ import annotations

import logging
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cost_tracking import CostTracking

logger = logging.getLogger("app.core.cost")

# 每日限额常量
DAILY_LIMITS: dict[str, int] = {
    "llm_call": 50,
    "playwright_collect": 200,
}

# 各类型的单次费用（用于估算成本）
UNIT_PRICES: dict[str, float] = {
    "llm_call": 0.02,             # 元/次（近似）
    "playwright_collect": 0.005,  # 元/次
}


class CostController:
    """成本控制器：限额检查 + 用量记录。"""

    async def check_limit(
        self,
        client_id: UUID,
        cost_type: str,
        session: AsyncSession,
    ) -> bool:
        """
        检查是否已达今日限额。

        返回：
        - True: 未达限额，可继续
        - False: 已达限额，拒绝操作
        """
        daily_limit = DAILY_LIMITS.get(cost_type)
        if daily_limit is None:
            # 未配置限额的类型默认放行
            return True

        today = date.today()
        # 统计今日已用量
        result = await session.execute(
            select(func.coalesce(func.sum(CostTracking.quantity), 0))
            .where(
                CostTracking.client_id == client_id,
                CostTracking.cost_type == cost_type,
                func.date(CostTracking.created_at) == today,
            )
        )
        used = result.scalar_one() or 0

        if used >= daily_limit:
            logger.warning(
                "客户已达今日 %s 限额：client_id=%s used=%d limit=%d",
                cost_type,
                client_id,
                used,
                daily_limit,
            )
            return False
        return True

    async def record_usage(
        self,
        client_id: UUID,
        cost_type: str,
        quantity: int,
        session: AsyncSession,
    ) -> CostTracking:
        """
        记录用量到 cost_tracking 表。

        参数：
        - client_id: 客户 UUID
        - cost_type: 费用类型
        - quantity: 用量数量
        - session: 数据库 session
        """
        unit_price = UNIT_PRICES.get(cost_type, 0.0)
        estimated_cost = unit_price * quantity

        record = CostTracking(
            client_id=client_id,
            cost_type=cost_type,
            quantity=quantity,
            estimated_cost=estimated_cost,
        )
        session.add(record)
        await session.flush()

        logger.info(
            "用量记录：client_id=%s type=%s qty=%d cost=%.4f",
            client_id,
            cost_type,
            quantity,
            estimated_cost,
        )
        return record


# 全局单例
cost_controller = CostController()
