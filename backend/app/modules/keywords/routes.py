"""
关键词管理 API 路由

前缀：/api/v1/clients/{client_id}/keywords
所有端点需要 get_current_client_session 依赖（多租户权限验证）。

端点：
- GET    /        列表（支持 intent_tier / status 过滤）
- POST   /        创建关键词
- PATCH  /{id}    更新关键词
- DELETE /{id}    删除关键词
"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_client_session
from app.models.keyword import IntentTier, Keyword, KeywordStatus
from app.schemas.keywords import (
    KeywordCreateRequest,
    KeywordResponse,
    KeywordUpdateRequest,
)

logger = logging.getLogger("app.keywords.routes")

router = APIRouter(
    prefix="/api/v1/clients/{client_id}/keywords",
    tags=["关键词管理"],
)


@router.get("/", response_model=list[KeywordResponse])
async def list_keywords(
    client_id: UUID,
    intent_tier: IntentTier | None = Query(None, description="按意图层级过滤（T1/T2/T3）"),
    status_filter: KeywordStatus | None = Query(None, alias="status", description="按状态过滤"),
    session: AsyncSession = Depends(get_current_client_session),
) -> list[KeywordResponse]:
    """获取客户关键词列表，支持按意图层级和状态过滤。"""
    stmt = (
        select(Keyword)
        .where(Keyword.client_id == client_id)
        .order_by(Keyword.created_at.desc())
    )

    if intent_tier:
        stmt = stmt.where(Keyword.intent_tier == intent_tier)

    if status_filter:
        stmt = stmt.where(Keyword.status == status_filter)

    result = await session.execute(stmt)
    keywords = result.scalars().all()
    return [KeywordResponse.model_validate(k) for k in keywords]


@router.post("/", response_model=KeywordResponse, status_code=status.HTTP_201_CREATED)
async def create_keyword(
    client_id: UUID,
    request: KeywordCreateRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> KeywordResponse:
    """创建新关键词。"""
    keyword = Keyword(
        client_id=client_id,
        keyword=request.keyword,
        intent_tier=request.intent_tier,
        status=request.status,
        seasonal_tags=request.seasonal_tags or [],
    )
    session.add(keyword)
    await session.flush()
    await session.refresh(keyword)

    logger.info("create_keyword: 已创建 client_id=%s keyword=%r", client_id, request.keyword)
    return KeywordResponse.model_validate(keyword)


@router.patch("/{keyword_id}", response_model=KeywordResponse)
async def update_keyword(
    client_id: UUID,
    keyword_id: UUID,
    request: KeywordUpdateRequest,
    session: AsyncSession = Depends(get_current_client_session),
) -> KeywordResponse:
    """更新关键词字段（部分更新）。"""
    result = await session.execute(
        select(Keyword).where(
            Keyword.id == keyword_id,
            Keyword.client_id == client_id,
        )
    )
    keyword = result.scalar_one_or_none()

    if keyword is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"关键词不存在：keyword_id={keyword_id}",
        )

    if request.keyword is not None:
        keyword.keyword = request.keyword
    if request.intent_tier is not None:
        keyword.intent_tier = request.intent_tier
    if request.status is not None:
        keyword.status = request.status
    if request.seasonal_tags is not None:
        keyword.seasonal_tags = request.seasonal_tags

    await session.flush()
    await session.refresh(keyword)

    logger.info("update_keyword: keyword_id=%s 已更新", keyword_id)
    return KeywordResponse.model_validate(keyword)


@router.delete("/{keyword_id}")
async def delete_keyword(
    client_id: UUID,
    keyword_id: UUID,
    session: AsyncSession = Depends(get_current_client_session),
) -> Response:
    """删除关键词，返回 204 No Content。"""
    result = await session.execute(
        select(Keyword).where(
            Keyword.id == keyword_id,
            Keyword.client_id == client_id,
        )
    )
    keyword = result.scalar_one_or_none()

    if keyword is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"关键词不存在：keyword_id={keyword_id}",
        )

    await session.delete(keyword)
    await session.flush()

    logger.info("delete_keyword: keyword_id=%s 已删除", keyword_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
