"""来源采集器基类"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SourcePlatform(str, Enum):
    dianping = "dianping"
    amap = "amap"
    meituan = "meituan"
    baidu_map = "baidu_map"
    unknown = "unknown"


@dataclass
class SourceData:
    platform: SourcePlatform
    url: str
    merchant_name: str
    rating: float | None = None
    rating_count: int | None = None
    review_count: int | None = None
    price_per_person: float | None = None
    tags: list[str] = field(default_factory=list)
    top_keywords: list[str] = field(default_factory=list)
    raw_html: str = ""
    success: bool = True
    error_message: str | None = None


class SourceCollector(ABC):
    """来源数据采集器抽象基类"""
    platform: SourcePlatform = SourcePlatform.unknown

    @abstractmethod
    async def can_handle(self, url: str) -> bool:
        """判断是否能处理该 URL"""
        ...

    @abstractmethod
    async def collect(self, url: str) -> SourceData:
        """采集指定 URL 的数据"""
        ...

    def extract_domain(self, url: str) -> str:
        from urllib.parse import urlparse
        return urlparse(url).netloc
