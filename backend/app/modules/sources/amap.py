"""高德地图来源采集器"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from app.modules.sources.base import SourceCollector, SourceData, SourcePlatform

# 正面评价高频词关键词列表
_POSITIVE_KEYWORDS = [
    "服务", "环境", "口味", "性价比", "食材",
    "新鲜", "卫生", "干净", "好吃", "美味",
    "推荐", "值得", "满意", "专业", "热情",
]


class AmapCollector(SourceCollector):
    """高德地图采集器"""

    platform = SourcePlatform.amap

    async def can_handle(self, url: str) -> bool:
        """判断是否能处理该 URL"""
        return "amap.com" in url or "gaode.com" in url

    async def collect(self, url: str) -> SourceData:
        """采集高德地图页面数据"""
        try:
            html = await self._fetch_page(url)
            soup = BeautifulSoup(html, "html.parser")

            # 提取商家名
            merchant_name = self._extract_name(soup)

            # 提取评分
            rating = self._extract_rating(soup)

            # 提取评论数
            review_count = self._extract_review_count(soup)

            # 提取人均消费
            price_per_person = self._extract_price(soup)

            # 提取标签（营业时间放首位）
            tags = self._extract_tags_with_hours(soup)

            # 提取高频词
            top_keywords = self._extract_keywords(soup)

            return SourceData(
                platform=self.platform,
                url=url,
                merchant_name=merchant_name,
                rating=rating,
                review_count=review_count,
                price_per_person=price_per_person,
                tags=tags,
                top_keywords=top_keywords,
                raw_html=html,
                success=True,
            )
        except Exception as e:
            return SourceData(
                platform=self.platform,
                url=url,
                merchant_name="",
                success=False,
                error_message=str(e),
            )

    async def _fetch_page(self, url: str) -> str:
        """占位实现，真实实现用 Playwright"""
        return ""

    def _extract_name(self, soup: BeautifulSoup) -> str:
        """提取商家名称"""
        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)

        name_el = soup.find(class_=lambda c: c and "shopName" in c)
        if name_el:
            return name_el.get_text(strip=True)

        return ""

    def _extract_rating(self, soup: BeautifulSoup) -> float | None:
        """提取评分"""
        for el in soup.find_all(
            class_=lambda c: c and ("rating" in c.lower() or "score" in c.lower())
        ):
            text = el.get_text(strip=True)
            try:
                value = float(text)
                if 0.0 <= value <= 10.0:
                    return value
            except ValueError:
                continue
        return None

    def _extract_review_count(self, soup: BeautifulSoup) -> int | None:
        """提取评论数"""
        text = soup.get_text()
        match = re.search(r"(\d+)\s*[条个]?[评点]", text)
        if match:
            return int(match.group(1))
        return None

    def _extract_price(self, soup: BeautifulSoup) -> float | None:
        """提取人均消费"""
        text = soup.get_text()
        match = re.search(r"人均[：:￥¥]?\s*(\d+)", text)
        if match:
            return float(match.group(1))
        return None

    def _extract_business_hours(self, soup: BeautifulSoup) -> str | None:
        """提取营业时间"""
        text = soup.get_text()
        match = re.search(r"营业时间[：:]?\s*(.+)", text)
        if match:
            return match.group(1).strip()
        return None

    def _extract_tags_with_hours(self, soup: BeautifulSoup) -> list[str]:
        """提取标签，营业时间放首位，最多 10 个"""
        tags: list[str] = []

        # 营业时间放首位
        hours = self._extract_business_hours(soup)
        if hours:
            tags.append(hours)

        for el in soup.find_all(class_=lambda c: c and "tag" in c.lower()):
            text = el.get_text(strip=True)
            if text and text not in tags:
                tags.append(text)
            if len(tags) >= 10:
                break

        return tags

    def _extract_keywords(self, soup: BeautifulSoup) -> list[str]:
        """从页面文本中提取正面评价高频关键词，最多 15 个"""
        text = soup.get_text()
        found = []
        for kw in _POSITIVE_KEYWORDS:
            if kw in text and kw not in found:
                found.append(kw)
            if len(found) >= 15:
                break
        return found
