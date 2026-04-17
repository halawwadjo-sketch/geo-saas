"""
采集器抽象基类和数据结构定义

提供：
- AdapterStatus: 适配器健康状态枚举
- MentionInfo: 品牌提及信息
- SourceRef: 引用来源
- RawSearchResult: 原始搜索结果
- SearchAdapter: 搜索适配器抽象基类
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class AdapterStatus(str, Enum):
    """适配器健康状态。"""

    healthy = "healthy"  # 最近24h成功率 >90%
    degraded = "degraded"  # 最近24h成功率 50-90%
    offline = "offline"  # 最近24h成功率 <50% 或不可用


@dataclass
class MentionInfo:
    """品牌/商家提及信息。"""

    merchant_name: str
    position: int  # 在回答中的位置（0-based）
    context: str  # 提及的上下文句子（前后各1句）
    mention_type: str  # "direct"（直接提及）| "indirect"（间接提及）
    confidence: float  # 0.0-1.0


@dataclass
class SourceRef:
    """引用来源信息。"""

    url: str
    title: str
    domain: str


@dataclass
class RawSearchResult:
    """AI 搜索引擎采集的原始结果。"""

    engine: str  # "doubao" | "tongyi"
    keyword: str
    location: str | None
    raw_text: str  # AI 回答原文
    mentions: list[MentionInfo] = field(default_factory=list)
    sources: list[SourceRef] = field(default_factory=list)
    screenshot_path: str | None = None
    collected_at: str = ""  # ISO 格式时间戳
    success: bool = True
    error_message: str | None = None


class SearchAdapter(ABC):
    """AI 搜索引擎采集适配器抽象基类。"""

    engine_name: str = ""

    @abstractmethod
    async def query(self, keyword: str, location: str | None = None) -> RawSearchResult:
        """执行搜索，返回原始结果。"""
        ...

    @abstractmethod
    async def health_check(self) -> AdapterStatus:
        """检查适配器健康状态（基于最近24h成功率）。"""
        ...

    async def __aenter__(self) -> SearchAdapter:
        return self

    async def __aexit__(self, *args: Any) -> None:
        pass
