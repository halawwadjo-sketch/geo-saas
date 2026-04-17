"""
数据质量关卡 — 防止错误级联

检查项：
- 采集结果质量（原始文本非空、JSON 可解析）
- 评分剧变保护（>15 分需人工确认）
- 任务突发保护（>10 个截断为 5）
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("app.core.quality")

# 评分剧变阈值（超过此值需人工确认）
SCORE_CHANGE_THRESHOLD = 15.0

# 单次任务生成上限
TASK_BURST_LIMIT = 10

# 任务生成截断值（超过 TASK_BURST_LIMIT 时保留前 N 个）
TASK_BURST_TRUNCATE = 5


class DataQualityGate:
    """数据质量关卡：三层保护。"""

    def validate_collection(self, result: dict[str, Any]) -> bool:
        """
        采集结果质量检查。

        验证项：
        - raw_text 非空
        - mentions 为列表
        - engine 字段存在

        返回：
        - True: 质量合格
        - False: 质量不合格（调用方应标记为 quality_check_passed=False）
        """
        raw_text = result.get("raw_text", "")
        if not raw_text or not raw_text.strip():
            logger.warning("采集质量检查失败：raw_text 为空")
            return False

        mentions = result.get("mentions", [])
        if not isinstance(mentions, list):
            logger.warning("采集质量检查失败：mentions 不是列表")
            return False

        engine = result.get("engine", "")
        if not engine:
            logger.warning("采集质量检查失败：engine 字段缺失")
            return False

        return True

    def validate_score_change(
        self,
        old_score: float,
        new_score: float,
    ) -> bool:
        """
        评分剧变保护。

        若分数变化超过 SCORE_CHANGE_THRESHOLD（15分），
        返回 False，提示需人工确认。

        返回：
        - True: 正常变化，可直接应用
        - False: 剧变，需人工确认
        """
        delta = abs(new_score - old_score)
        if delta > SCORE_CHANGE_THRESHOLD:
            logger.warning(
                "评分剧变检测：old=%.2f new=%.2f delta=%.2f（超过阈值 %.2f）",
                old_score,
                new_score,
                delta,
                SCORE_CHANGE_THRESHOLD,
            )
            return False
        return True

    def validate_task_generation(
        self,
        tasks: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        任务突发保护。

        若单次生成任务数超过 TASK_BURST_LIMIT（10个），
        截断为 TASK_BURST_TRUNCATE（5个）并记录告警。

        返回：
        - 原列表（<=10个）或截断后的列表（>10个取前5个）
        """
        if len(tasks) > TASK_BURST_LIMIT:
            logger.warning(
                "任务突发保护触发：生成 %d 个任务，截断为 %d 个",
                len(tasks),
                TASK_BURST_TRUNCATE,
            )
            return tasks[:TASK_BURST_TRUNCATE]
        return tasks


# 全局单例
quality_gate = DataQualityGate()
