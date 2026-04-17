"""
知识图谱服务 — 商家 extra_info JSONB 原子读写

所有写入操作通过 Pydantic 验证，使用 jsonb_set()/|| 原子更新，
避免并发读-改-写竞态。
"""
from __future__ import annotations

import json as _json
import logging
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.merchant import Merchant

logger = logging.getLogger("app.core.knowledge_graph")


class MerchantExtraSchema(BaseModel):
    """
    商家 extra_info JSONB 的 Pydantic 验证模型。

    仅允许已知 key，拒绝未知字段（extra='forbid'）。
    调用方应扩展此 schema 添加新字段，而非绕过验证。
    """

    model_config = {"extra": "forbid"}

    # 营业时间（可选）
    business_hours: str | None = None
    # 品牌故事（可选）
    brand_story: str | None = None
    # 菜系/特色（可选，餐饮场景）
    cuisine_type: str | None = None
    # 人均消费（元）
    avg_price: float | None = None
    # 特色服务列表
    special_services: list[str] | None = None
    # 合作平台列表（如美团、饿了么）
    partner_platforms: list[str] | None = None
    # SEO 关键词列表
    seo_keywords: list[str] | None = None
    # 最后更新备注
    last_update_note: str | None = None


class KnowledgeGraphService:
    """商家知识图谱服务：原子读写 extra_info JSONB。"""

    async def get_merchant_extra(
        self,
        merchant_id: UUID,
        key: str,
        session: AsyncSession,
    ) -> Any:
        """
        读取 merchant.extra_info 中指定 key 的值。

        参数：
        - merchant_id: 商家 UUID
        - key: extra_info 中的字段名

        返回：
        - 对应值，或 None（key 不存在/商家不存在）
        """
        result = await session.execute(
            select(Merchant.extra_info).where(Merchant.id == merchant_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return row.get(key)

    async def update_merchant_extra(
        self,
        merchant_id: UUID,
        key: str,
        value: Any,
        session: AsyncSession,
    ) -> None:
        """
        原子更新 merchant.extra_info 中的单个 key。

        使用 jsonb_set() 原子操作，避免并发读-改-写竞态。
        写入前通过 MerchantExtraSchema 验证 key 合法性。

        抛出：
        - ValidationError: key 不在 schema 允许列表中
        """
        # Pydantic 验证：仅允许 schema 中已知的 key
        MerchantExtraSchema(**{key: value})

        # jsonb_set(target, path, new_value, create_missing=true)
        # 使用参数绑定防止 SQL 注入（key 已通过 Pydantic 白名单验证）
        await session.execute(
            sa_text(
                "UPDATE merchants "
                "SET extra_info = jsonb_set(extra_info, :path, :value::jsonb, true) "
                "WHERE id = :merchant_id"
            ).bindparams(
                path=f"{{{key}}}",
                value=_json.dumps(value, ensure_ascii=False),
                merchant_id=merchant_id,
            )
        )
        logger.info(
            "extra_info 原子更新：merchant_id=%s key=%s",
            merchant_id,
            key,
        )

    async def merge_merchant_extra(
        self,
        merchant_id: UUID,
        data: dict[str, Any],
        session: AsyncSession,
    ) -> None:
        """
        原子合并多个 key 到 merchant.extra_info。

        使用 PostgreSQL || 操作符原子合并，写入前 Pydantic 验证。
        已存在的 key 会被覆盖，新 key 会被添加。

        抛出：
        - ValidationError: data 中含有 schema 不允许的 key
        """
        # Pydantic 验证：所有 key 必须在 schema 允许列表中
        MerchantExtraSchema(**data)

        await session.execute(
            sa_text(
                "UPDATE merchants "
                "SET extra_info = extra_info || :data::jsonb "
                "WHERE id = :merchant_id"
            ).bindparams(
                data=_json.dumps(data, ensure_ascii=False),
                merchant_id=merchant_id,
            )
        )
        logger.info(
            "extra_info 原子合并：merchant_id=%s keys=%s",
            merchant_id,
            list(data.keys()),
        )


# 全局单例
knowledge_graph = KnowledgeGraphService()
