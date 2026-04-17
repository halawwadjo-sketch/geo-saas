"""
采集器相关 Pydantic v2 请求/响应模型
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TriggerRequest(BaseModel):
    """触发采集任务的请求体。"""

    model_config = ConfigDict(from_attributes=True)

    client_id: UUID
    keyword_ids: list[UUID] | None = None  # None = 采集该客户所有关键词
    engines: list[str] = ["doubao", "tongyi"]
    force: bool = False  # 忽略冷却期强制采集


class CollectionResultResponse(BaseModel):
    """单条采集结果的响应体。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    keyword_id: UUID
    engine: str
    raw_text: str
    mentions_count: int
    collected_at: datetime
    quality_check_passed: bool


class HealthResponse(BaseModel):
    """采集器健康状态响应。"""

    model_config = ConfigDict(from_attributes=True)

    doubao: str  # "healthy" | "degraded" | "offline"
    tongyi: str
    last_check: datetime


class StatusResponse(BaseModel):
    """采集器状态响应。"""

    model_config = ConfigDict(from_attributes=True)

    running_tasks: int
    pending_keywords: int
    last_collection: datetime | None
