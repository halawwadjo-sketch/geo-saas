"""
内容生成相关 Pydantic Schema

包含：
- GenerateContentRequest: 生成内容请求体
- GeneratedContentResponse: 内容详情响应
- UpdateContentStatusRequest: 更新内容状态请求
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.generated_content import ContentStatus


class GenerateContentRequest(BaseModel):
    """生成内容请求。"""

    # 目标平台，如 dianping / amap
    platform: str = Field(..., description="目标平台（dianping / amap）")

    # 内容类型，如 title / description / long_post
    content_type: str = Field(..., description="内容类型（title / description / long_post）")

    # 目标搜索引擎，默认 doubao
    target_engine: str = Field(default="doubao", description="目标 AI 搜索引擎")

    # 生成变体数量，默认 1，最多 5
    variant_count: int = Field(default=1, ge=1, le=5, description="生成变体数量（1-5）")


class GeneratedContentResponse(BaseModel):
    """生成内容响应。"""

    id: UUID
    platform: str
    content_type: str
    content_text: str
    quality_check: dict[str, Any]
    ai_trace_flags: dict[str, Any]
    sensitive_flags: dict[str, Any]
    status: ContentStatus
    created_at: datetime

    model_config = {"from_attributes": True}


class UpdateContentStatusRequest(BaseModel):
    """更新内容状态请求。"""

    status: ContentStatus = Field(..., description="新内容状态")
