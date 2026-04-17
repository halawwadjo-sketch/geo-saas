"""来源分析 Pydantic v2 模型"""
from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SourceAnalyzeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    merchant_id: UUID
    urls: list[str]


class SourceDataResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    platform: str
    url: str
    merchant_name: str
    rating: float | None = None
    rating_count: int | None = None
    review_count: int | None = None
    price_per_person: float | None = None
    tags: list[str] = []
    top_keywords: list[str] = []
    success: bool


class PlatformInfo(BaseModel):
    platform: str
    domain_patterns: list[str]
    supported: bool = True
