"""
关键词管理 Pydantic v2 Schema
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.keyword import IntentTier, KeywordStatus


class KeywordCreateRequest(BaseModel):
    """创建关键词请求体。"""

    keyword: str = Field(..., min_length=1, max_length=500, description="关键词文本")
    intent_tier: IntentTier = Field(..., description="意图层级（T1/T2/T3）")
    status: KeywordStatus = Field(default=KeywordStatus.active, description="状态")
    seasonal_tags: list[str] = Field(default_factory=list, description="季节性标签列表")


class KeywordUpdateRequest(BaseModel):
    """更新关键词请求体（所有字段可选）。"""

    keyword: str | None = Field(None, min_length=1, max_length=500)
    intent_tier: IntentTier | None = None
    status: KeywordStatus | None = None
    seasonal_tags: list[str] | None = None


class KeywordResponse(BaseModel):
    """关键词响应体。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    keyword: str
    intent_tier: IntentTier
    status: KeywordStatus
    seasonal_tags: list[Any]
    cluster_id: str | None
    created_at: datetime
    updated_at: datetime
