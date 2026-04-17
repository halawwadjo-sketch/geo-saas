"""
降级管理器 — 五级自动降级

Level 0: 正常
Level 1: 降频（频率×0.5）
Level 2: 代理IP
Level 3: 切换账号
Level 4: 人工介入（停止采集）

失败3次 → 自动升一级；成功5次 → 自动降一级
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import IntEnum

logger = logging.getLogger("app.collector.degradation")


class DegradationLevel(IntEnum):
    """降级级别枚举。"""
    NORMAL = 0
    REDUCED_FREQUENCY = 1
    PROXY_IP = 2
    SWITCH_ACCOUNT = 3
    MANUAL_INTERVENTION = 4


# 触发升级所需的连续失败次数
FAILURE_THRESHOLD = 3
# 触发降级所需的连续成功次数
SUCCESS_THRESHOLD = 5


@dataclass
class DegradationState:
    """单个引擎的降级状态。"""
    engine: str
    level: DegradationLevel = DegradationLevel.NORMAL
    failure_count: int = 0
    success_count: int = 0
    escalation_reasons: list[str] = field(default_factory=list)


class DegradationManager:
    """
    降级管理器。

    每个引擎独立维护状态。
    失败3次自动升级，成功5次自动降级。
    """

    def __init__(self) -> None:
        self._states: dict[str, DegradationState] = {}

    def _create_state(self, engine: str) -> DegradationState:
        """创建初始状态。"""
        return DegradationState(engine=engine)

    def _get_state(self, engine: str) -> DegradationState:
        """获取引擎状态，不存在时自动创建。"""
        if engine not in self._states:
            self._states[engine] = self._create_state(engine)
        return self._states[engine]

    def get_current_level(self, engine: str) -> DegradationLevel:
        """获取引擎当前降级级别。"""
        return self._get_state(engine).level

    def escalate(self, engine: str, reason: str) -> DegradationLevel:
        """
        升一级降级。若已是最高级则保持不变。

        返回新的降级级别。
        """
        state = self._get_state(engine)
        if state.level < DegradationLevel.MANUAL_INTERVENTION:
            new_level = DegradationLevel(state.level + 1)
            state.level = new_level
            state.escalation_reasons.append(reason)
            logger.warning(
                "引擎降级升级：engine=%s level=%s reason=%s",
                engine,
                new_level.name,
                reason,
            )
        return state.level

    def deescalate(self, engine: str) -> DegradationLevel:
        """
        降一级。若已是最低级则保持不变。

        返回新的降级级别。
        """
        state = self._get_state(engine)
        if state.level > DegradationLevel.NORMAL:
            new_level = DegradationLevel(state.level - 1)
            state.level = new_level
            logger.info(
                "引擎降级降低：engine=%s level=%s",
                engine,
                new_level.name,
            )
        return state.level

    def record_failure(self, engine: str, error: str) -> None:
        """
        记录一次失败。

        failure_count++，>=3 时自动升级；success_count 重置为 0。
        """
        state = self._get_state(engine)
        state.success_count = 0
        state.failure_count += 1
        logger.debug(
            "引擎失败记录：engine=%s failure_count=%d error=%s",
            engine,
            state.failure_count,
            error,
        )
        if state.failure_count >= FAILURE_THRESHOLD:
            self.escalate(engine, f"连续失败 {state.failure_count} 次: {error}")
            state.failure_count = 0  # 重置失败计数

    def record_success(self, engine: str) -> None:
        """
        记录一次成功。

        success_count++，>=5 且 level>NORMAL 时自动降级；failure_count 重置为 0。
        """
        state = self._get_state(engine)
        state.failure_count = 0
        state.success_count += 1
        logger.debug(
            "引擎成功记录：engine=%s success_count=%d",
            engine,
            state.success_count,
        )
        if state.success_count >= SUCCESS_THRESHOLD and state.level > DegradationLevel.NORMAL:
            self.deescalate(engine)
            state.success_count = 0  # 重置成功计数

    def should_skip_collection(self, engine: str) -> bool:
        """若级别为 MANUAL_INTERVENTION，跳过采集。"""
        return self._get_state(engine).level == DegradationLevel.MANUAL_INTERVENTION

    def get_frequency_multiplier(self, engine: str) -> float:
        """
        返回采集频率乘数。

        Level >= REDUCED_FREQUENCY → 0.5（降频）
        Level == NORMAL → 1.0（正常）
        """
        state = self._get_state(engine)
        if state.level >= DegradationLevel.REDUCED_FREQUENCY:
            return 0.5
        return 1.0


# 全局单例
degradation_manager = DegradationManager()
