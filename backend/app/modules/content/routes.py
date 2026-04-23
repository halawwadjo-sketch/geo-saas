"""
AI 内容生成 API 路由

前缀：/api/v1/clients/{client_id}/contents
所有端点需要 get_current_client_session 依赖（多租户权限验证）。
"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm_client import LLMNotConfiguredError
from app.deps import get_current_client_session
from app.models.generated_content import ContentStatus, GeneratedContent
from app.modules.content.service import content_generation_service
from app.modules.content.tasks import generate_content_for_client
from app.schemas.content import (
    GenerateContentRequest,
    GeneratedContentResponse,
    UpdateContentStatusRequest,
)

logger = logging.getLogger("app.content.routes")

router = APIRouter(
    prefix="/api/v1/clients/{client_id}/contents",
    tags=["AI 内容生成"],
)


@router.post(
    "/generate",
    response_model=list[GeneratedContentResponse],
    summary="同步生成内容",
)
async def generate_content(
    client_id: UUID,
    request: GenerateContentRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> list[GeneratedContentResponse]:
    """
    同步调用 LLM 生成优化内容。

    返回生成的内容列表。LLM 未配置时返回 503。
    """
    try:
        records = await content_generation_service.generate_content(
            client_id=client_id,
            platform=request.platform,
            content_type=request.content_type,
            target_engine=request.target_engine,
            variant_count=request.variant_count,
            session=session,
        )
    except LLMNotConfiguredError as exc:
        logger.warning("generate_content: LLM 未配置 client_id=%s error=%s", client_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"LLM 服务未配置或未启用：{exc}",
        ) from exc

    return [GeneratedContentResponse.model_validate(r) for r in records]


@router.post(
    "/generate/async",
    summary="异步生成内容",
)
async def generate_content_async(
    client_id: UUID,
    request: GenerateContentRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> dict:
    """
    提交 Celery 异步任务生成内容，立即返回 task_id。
    """
    task = generate_content_for_client.delay(
        str(client_id),
        request.platform,
        request.content_type,
        request.variant_count,
    )
    logger.info(
        "generate_content_async: 任务已提交 client_id=%s task_id=%s",
        client_id,
        task.id,
    )
    return {"task_id": task.id}


@router.get(
    "/",
    response_model=list[GeneratedContentResponse],
    summary="分页查询内容列表",
)
async def list_contents(
    client_id: UUID,
    platform: str | None = Query(default=None, description="按平台过滤"),
    content_status: ContentStatus | None = Query(
        default=None, alias="status", description="按状态过滤"
    ),
    limit: int = Query(default=20, ge=1, le=100, description="每页条数"),
    offset: int = Query(default=0, ge=0, description="偏移量"),
    session: AsyncSession = Depends(get_current_client_session),
) -> list[GeneratedContentResponse]:
    """
    分页查询客户的生成内容，支持按平台和状态过滤。
    """
    stmt = select(GeneratedContent).where(
        GeneratedContent.client_id == client_id
    )

    if platform is not None:
        stmt = stmt.where(GeneratedContent.platform == platform)

    if content_status is not None:
        stmt = stmt.where(GeneratedContent.status == content_status)

    stmt = (
        stmt.order_by(GeneratedContent.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    result = await session.execute(stmt)
    records = result.scalars().all()
    return [GeneratedContentResponse.model_validate(r) for r in records]


@router.get(
    "/{content_id}",
    response_model=GeneratedContentResponse,
    summary="查询内容详情",
)
async def get_content(
    client_id: UUID,
    content_id: UUID,
    session: AsyncSession = Depends(get_current_client_session),
) -> GeneratedContentResponse:
    """
    查询指定内容的详情。
    """
    result = await session.execute(
        select(GeneratedContent).where(
            GeneratedContent.id == content_id,
            GeneratedContent.client_id == client_id,
        )
    )
    record = result.scalar_one_or_none()

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"内容不存在：content_id={content_id}",
        )

    return GeneratedContentResponse.model_validate(record)


@router.patch(
    "/{content_id}/status",
    response_model=GeneratedContentResponse,
    summary="更新内容状态",
)
async def update_content_status(
    client_id: UUID,
    content_id: UUID,
    request: UpdateContentStatusRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> GeneratedContentResponse:
    """
    更新指定内容的状态（如从 draft 改为 reviewing / approved / rejected）。
    """
    result = await session.execute(
        select(GeneratedContent).where(
            GeneratedContent.id == content_id,
            GeneratedContent.client_id == client_id,
        )
    )
    record = result.scalar_one_or_none()

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"内容不存在：content_id={content_id}",
        )

    record.status = request.status
    await session.flush()
    await session.refresh(record)

    logger.info(
        "update_content_status: content_id=%s -> status=%s",
        content_id,
        request.status,
    )
    return GeneratedContentResponse.model_validate(record)
