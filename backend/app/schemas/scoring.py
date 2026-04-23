"""
评分模块 Pydantic v2 响应模型
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ScoreResponse(BaseModel):
    """单条评分历史的响应体。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    engine: str
    total_score: float
    dimension_scores: dict[str, Any]
    confidence_levels: dict[str, Any]
    created_at: datetime


class DiagnosticIssueResponse(BaseModel):
    """单条诊断问题的响应体。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dimension: str
    severity: str
    impact_score: float
    fix_suggestion: str | None
    status: str
    created_at: datetime
