"""DOM 指纹变化检测器"""
from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass

logger = logging.getLogger("app.collector.format_detector")


@dataclass
class PageFingerprint:
    """页面 DOM 指纹。"""
    engine: str
    fingerprint: str
    class_tokens: list[str]


class FormatChangeDetector:
    """
    DOM 指纹变化检测器。

    通过提取页面 class 属性词集合生成指纹，
    比较 Jaccard 相似度检测 DOM 结构变化。
    """

    def __init__(self) -> None:
        # engine -> PageFingerprint
        self._fingerprints: dict[str, PageFingerprint] = {}

    def compute_fingerprint(self, html: str, engine: str) -> str:
        """
        提取 HTML 中所有 class 属性值，排序去重后计算 md5。

        流程：
        1. 用正则提取所有 class="..." 中的词
        2. 排序去重
        3. "|".join → md5 hex
        """
        # 提取所有 class 属性值（支持单引号和双引号）
        class_values = re.findall(r'class=["\']([^"\']+)["\']', html)
        tokens: set[str] = set()
        for val in class_values:
            for token in val.split():
                if token:
                    tokens.add(token)

        sorted_tokens = sorted(tokens)
        fingerprint_str = "|".join(sorted_tokens)
        return hashlib.md5(fingerprint_str.encode("utf-8")).hexdigest()

    def _extract_tokens(self, html: str) -> set[str]:
        """提取 HTML 中所有 class token 集合（用于相似度计算）。"""
        class_values = re.findall(r'class=["\']([^"\']+)["\']', html)
        tokens: set[str] = set()
        for val in class_values:
            for token in val.split():
                if token:
                    tokens.add(token)
        return tokens

    def _similarity(self, fp1: str, fp2: str) -> float:
        """
        Jaccard 相似度：将两个指纹字符串按 "|" 分割成集合计算。

        相似度 = |交集| / |并集|
        """
        # 处理空字符串情况
        set1 = set(fp1.split("|")) if fp1 else set()
        set2 = set(fp2.split("|")) if fp2 else set()

        # 去掉空字符串（由于 split 空字符串产生）
        set1.discard("")
        set2.discard("")

        if not set1 and not set2:
            return 1.0

        intersection = len(set1 & set2)
        union = len(set1 | set2)

        if union == 0:
            return 1.0

        return intersection / union

    def check_for_changes(self, html: str, engine: str) -> bool:
        """
        与历史指纹对比，相似度 < 0.8 时返回 True（检测到变化）。

        首次无历史记录时自动存储并返回 False。
        """
        new_fingerprint = self.compute_fingerprint(html, engine)

        if engine not in self._fingerprints:
            # 首次：存储并返回 False（无变化）
            self.update_fingerprint(html, engine)
            return False

        old_fp = self._fingerprints[engine]
        # 从旧指纹重建 tokens（用于 Jaccard 计算）
        # 直接用指纹的 md5 值无法计算 Jaccard，需存储原始 tokens

        old_tokens = old_fp.class_tokens
        new_tokens = sorted(self._extract_tokens(html))

        old_set = set(old_tokens)
        new_set = set(new_tokens)

        if not old_set and not new_set:
            return False

        intersection = len(old_set & new_set)
        union = len(old_set | new_set)
        similarity = intersection / union if union > 0 else 1.0

        if similarity < 0.8:
            logger.warning(
                "DOM 指纹变化检测：engine=%s similarity=%.3f",
                engine,
                similarity,
            )
            return True

        return False

    def update_fingerprint(self, html: str, engine: str) -> PageFingerprint:
        """更新内存中存储的指纹。"""
        fingerprint_hash = self.compute_fingerprint(html, engine)
        tokens = sorted(self._extract_tokens(html))

        fp = PageFingerprint(
            engine=engine,
            fingerprint=fingerprint_hash,
            class_tokens=tokens,
        )
        self._fingerprints[engine] = fp
        logger.debug("DOM 指纹已更新：engine=%s", engine)
        return fp


# 全局单例
format_detector = FormatChangeDetector()
