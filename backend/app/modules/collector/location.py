"""位置管理器 — 模拟用户位置搜索"""
from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger("app.collector.location")

# 含位置意图的关键词特征
LOCATION_KEYWORDS = ["附近", "周边", "本地", "哪里好", "附近有没有", "就近"]

# 周边区域占位名称列表（模拟）
_SURROUNDING_DISTRICTS = [
    "东区",
    "西区",
    "南区",
    "北区",
    "中心区",
    "新区",
]


@dataclass
class LocationInfo:
    """位置信息。"""
    city: str
    district: str
    lat: float
    lng: float


class LocationManager:
    """位置管理器：判断是否需要多地点采集，并生成采集位置列表。"""

    def should_use_multi_location(self, keyword: str) -> bool:
        """关键词含 LOCATION_KEYWORDS 中任一词时，返回 True。"""
        for loc_kw in LOCATION_KEYWORDS:
            if loc_kw in keyword:
                return True
        return False

    def get_collection_locations(
        self,
        client_location: LocationInfo,
        max_locations: int = 4,
    ) -> list[LocationInfo]:
        """
        返回 [client_location] + 最多 max_locations-1 个周边占位位置。

        周边位置用城市名 + 不同区域名模拟，坐标保持与 client_location 一致（占位）。
        """
        locations = [client_location]
        remaining = max_locations - 1

        for district in _SURROUNDING_DISTRICTS[:remaining]:
            locations.append(
                LocationInfo(
                    city=client_location.city,
                    district=district,
                    lat=client_location.lat,
                    lng=client_location.lng,
                )
            )

        return locations

    def format_query_with_location(
        self,
        keyword: str,
        location: LocationInfo,
    ) -> str:
        """拼接 "{keyword} {location.city}{location.district}"。"""
        return f"{keyword} {location.city}{location.district}"


# 全局单例
location_manager = LocationManager()
