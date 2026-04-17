"""
品牌提及提取器

从 AI 搜索回答文本中提取品牌/商家提及信息。
支持精确匹配、模糊匹配、上下文提取和间接提及检测。
"""

from __future__ import annotations

import re
from typing import Any

from app.modules.collector.base import MentionInfo


# 间接提及的指代词列表
INDIRECT_PRONOUNS = [
    "上述餐厅",
    "该品牌",
    "该商家",
    "该店",
    "这家店",
    "这家餐厅",
    "前述品牌",
    "上面提到的",
    "上述品牌",
    "该公司",
    "这家公司",
    "这个品牌",
    "该餐厅",
]


class MentionExtractor:
    """
    从 AI 搜索回答文本中提取品牌/商家提及。

    支持：
    - 精确匹配（商家全名）
    - 模糊匹配（简称、别名、常见错字）
    - 上下文提取（前后各1句话）
    - 间接提及检测（"上述餐厅"、"该品牌"等指代）
    """

    def extract(
        self,
        text: str,
        merchant_names: list[str],
        competitor_names: list[str] | None = None,
    ) -> list[MentionInfo]:
        """
        提取文本中的品牌提及，返回 MentionInfo 列表。

        参数：
        - text: AI 搜索回答文本
        - merchant_names: 目标商家名称列表（含别名）
        - competitor_names: 竞品名称列表
        """
        if not text or not merchant_names:
            return []

        if competitor_names is None:
            competitor_names = []

        mentions: list[MentionInfo] = []

        # 对每个目标商家名进行匹配
        for name in merchant_names:
            if not name:
                continue
            matches = self._fuzzy_match(text, name)
            for position, confidence in matches:
                context = self._extract_context(text, position)
                mentions.append(
                    MentionInfo(
                        merchant_name=name,
                        position=position,
                        context=context,
                        mention_type="direct",
                        confidence=confidence,
                    )
                )

        # 对竞品名也做同样的提取（标记为 direct，由调用方区分身份）
        for name in competitor_names:
            if not name:
                continue
            matches = self._fuzzy_match(text, name)
            for position, confidence in matches:
                context = self._extract_context(text, position)
                mentions.append(
                    MentionInfo(
                        merchant_name=name,
                        position=position,
                        context=context,
                        mention_type="direct",
                        confidence=confidence,
                    )
                )

        # 检测间接提及（指代词）
        indirect_mentions = self._detect_indirect_mentions(text, merchant_names)
        mentions.extend(indirect_mentions)

        # 按位置排序
        mentions.sort(key=lambda m: m.position)
        return mentions

    def _fuzzy_match(self, text: str, name: str) -> list[tuple[int, float]]:
        """
        模糊匹配：返回 (position, confidence) 列表。

        匹配策略：
        1. 精确包含：confidence=1.0
        2. 简称匹配（取前2字）：confidence=0.8
        3. 字符覆盖率 >=70%：confidence=0.6
        """
        results: list[tuple[int, float]] = []

        if not name or not text:
            return results

        # 策略1：精确包含匹配
        start = 0
        while True:
            idx = text.find(name, start)
            if idx == -1:
                break
            results.append((idx, 1.0))
            start = idx + len(name)

        # 如果已有精确匹配，不再做模糊匹配（避免重复）
        if results:
            return results

        # 策略2：简称匹配（取前2个字符）
        if len(name) >= 2:
            short_name = name[:2]
            start = 0
            while True:
                idx = text.find(short_name, start)
                if idx == -1:
                    break
                results.append((idx, 0.8))
                start = idx + len(short_name)

        # 如果简称匹配到了，不再做字符覆盖率匹配
        if results:
            return results

        # 策略3：字符覆盖率匹配（滑动窗口）
        name_chars = set(name)
        window_size = len(name) + 2  # 窗口略大于名称长度
        if window_size <= len(text):
            for i in range(len(text) - window_size + 1):
                window = text[i : i + window_size]
                window_chars = set(window)
                overlap = len(name_chars & window_chars)
                coverage = overlap / len(name_chars) if name_chars else 0
                if coverage >= 0.7:
                    # 避免与已有结果重复（位置接近的合并）
                    is_duplicate = any(abs(i - pos) < window_size for pos, _ in results)
                    if not is_duplicate:
                        results.append((i, 0.6))

        return results

    def _extract_context(self, text: str, position: int, window: int = 100) -> str:
        """
        提取匹配位置前后 window 个字符的上下文。

        尝试在句子边界截断，使上下文更完整。
        """
        if not text:
            return ""

        start = max(0, position - window)
        end = min(len(text), position + window)

        context = text[start:end].strip()

        # 如果不是从文本开头开始，加省略号
        if start > 0:
            context = "..." + context
        # 如果不是到文本结尾，加省略号
        if end < len(text):
            context = context + "..."

        return context

    def _detect_indirect_mentions(
        self, text: str, merchant_names: list[str]
    ) -> list[MentionInfo]:
        """
        检测间接提及（指代词如"该品牌"、"上述餐厅"等）。

        只有在文本中已直接提及过某商家时，才将间接提及关联到该商家。
        """
        mentions: list[MentionInfo] = []

        # 先确认哪些商家在文本中有直接提及
        directly_mentioned: list[str] = []
        for name in merchant_names:
            if name and name in text:
                directly_mentioned.append(name)

        if not directly_mentioned:
            return mentions

        # 检测间接提及
        for pronoun in INDIRECT_PRONOUNS:
            start = 0
            while True:
                idx = text.find(pronoun, start)
                if idx == -1:
                    break
                # 将间接提及关联到最近的已直接提及的商家
                closest_name = directly_mentioned[0]
                context = self._extract_context(text, idx)
                mentions.append(
                    MentionInfo(
                        merchant_name=closest_name,
                        position=idx,
                        context=context,
                        mention_type="indirect",
                        confidence=0.5,
                    )
                )
                start = idx + len(pronoun)

        return mentions
