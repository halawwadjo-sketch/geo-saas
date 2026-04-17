"""
采集器 API 路由

提供 4 个端点：
- POST /api/v1/collection/trigger — 触发采集任务
- GET  /api/v1/collection/status  — 查询采集状态
- GET  /api/v1/collection/results/{client_id} — 获取采集结果
- GET  /api/v1/collection/health  — 健康检查（公开）
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import get_current_user
from app.database import get_session
from app.modules.collector.service import CollectorService
from app.schemas.collector import (
    CollectionResultResponse,
    HealthResponse,
    StatusResponse,
    TriggerRequest,
)

router = APIRouter(prefix="/api/v1/collection", tags=["采集"])

# 服务实例（模块级单例）
_service = CollectorService()


@router.post("/trigger", dependencies=[Depends(get_current_user)])
async def trigger_collection(request: TriggerRequest) -> dict:
    """触发采集任务。"""
    # 获取数据库 session
    async for session in get_session():
        result = await _service.trigger_collection(request, session)
        return result
    return {"status": "error", "message": "无法获取数据库连接"}


@router.get("/status", dependencies=[Depends(get_current_user)])
async def get_status(client_id: UUID = Query(..., description="客户 ID")) -> StatusResponse:
    """查询采集状态。"""
    async for session in get_session():
        return await _service.get_status(client_id, session)
    # 不应该到这里，但需要满足类型检查
    return StatusResponse(running_tasks=0, pending_keywords=0, last_collection=None)


@router.get("/results/{client_id}", dependencies=[Depends(get_current_user)])
async def get_results(
    client_id: UUID,
    limit: int = Query(50, ge=1, le=200, description="返回结果数量上限"),
) -> list[CollectionResultResponse]:
    """获取采集结果。"""
    async for session in get_session():
        return await _service.get_results(client_id, session, limit)
    return []


@router.get("/health")
async def get_health() -> HealthResponse:
    """采集器健康检查（公开端点，无需认证）。"""
    return await _service.get_health()
