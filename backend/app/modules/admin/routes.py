"""
admin 路由 — 系统配置管理

端点：
- GET  /api/v1/admin/system-config/llm   读取 LLM 配置（api_key 脱敏）
- PUT  /api/v1/admin/system-config/llm   更新 LLM 配置（api_key 为空时保留原值）
- POST /api/v1/admin/system-config/llm/test  用当前配置做一次测试请求

所有端点均要求 admin 角色。
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.llm_client import LLMNotConfiguredError, llm_client
from app.core.system_config import system_config_service
from app.database import get_service_session
from app.deps import require_admin
from app.schemas.auth import TokenPayload
from app.schemas.system_config import (
    LLMConfigResponse,
    LLMConfigUpdateRequest,
)

logger = logging.getLogger("app.admin")

router = APIRouter(
    prefix=f"{settings.API_V1_PREFIX}/admin/system-config",
    tags=["管理-系统配置"],
)


def _mask_api_key(api_key: str | None) -> str:
    """将 api_key 脱敏，仅显示末 4 位。"""
    if not api_key:
        return ""
    if len(api_key) <= 4:
        return "****"
    return "*" * (len(api_key) - 4) + api_key[-4:]


async def _get_admin_session() -> AsyncSession:
    """获取 admin bypass 的 session（用于系统配置读写）。"""
    async with get_service_session() as session:
        yield session


@router.get(
    "/llm",
    response_model=LLMConfigResponse,
    summary="读取 LLM 中转站配置",
)
async def get_llm_config(
    _user: TokenPayload = Depends(require_admin),
) -> LLMConfigResponse:
    async with get_service_session() as session:
        cfg = await system_config_service.get_config(session, "llm")
    api_key = cfg.get("api_key", "") or ""
    return LLMConfigResponse(
        base_url=cfg.get("base_url", ""),
        api_key_masked=_mask_api_key(api_key),
        has_api_key=bool(api_key),
        model=cfg.get("model", ""),
        max_tokens=int(cfg.get("max_tokens", 2000)),
        temperature=float(cfg.get("temperature", 0.7)),
        enabled=bool(cfg.get("enabled", False)),
    )


@router.put(
    "/llm",
    response_model=LLMConfigResponse,
    summary="更新 LLM 中转站配置（api_key 为空则保留原值）",
)
async def update_llm_config(
    request: LLMConfigUpdateRequest,
    _user: TokenPayload = Depends(require_admin),
) -> LLMConfigResponse:
    async with get_service_session() as session:
        current = await system_config_service.get_config(session, "llm")

        # 合并更新：None/空字符串 api_key 保留原值
        updates = request.model_dump(exclude_none=True)
        # api_key 特殊处理：空字符串也视为"不修改"
        if "api_key" in updates and not updates["api_key"]:
            updates.pop("api_key")

        new_value = {**current, **updates}
        await system_config_service.update_config(session, "llm", new_value)

    api_key = new_value.get("api_key", "") or ""
    logger.info("LLM 配置已更新（admin=%s）", _user.sub)
    return LLMConfigResponse(
        base_url=new_value.get("base_url", ""),
        api_key_masked=_mask_api_key(api_key),
        has_api_key=bool(api_key),
        model=new_value.get("model", ""),
        max_tokens=int(new_value.get("max_tokens", 2000)),
        temperature=float(new_value.get("temperature", 0.7)),
        enabled=bool(new_value.get("enabled", False)),
    )


@router.post(
    "/llm/test",
    summary="用当前 LLM 配置做一次 ping 测试",
)
async def test_llm_config(
    _user: TokenPayload = Depends(require_admin),
) -> dict:
    """发送 'ping' 消息，成功则返回模型回复，用于验证中转站配置。"""
    try:
        reply = await llm_client.chat(
            system="你是测试助手，收到 ping 时回复 pong。",
            user="ping",
            max_tokens=20,
        )
        return {"success": True, "reply": reply}
    except LLMNotConfiguredError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:  # noqa: BLE001
        logger.error("LLM 测试失败：%s", e)
        return {"success": False, "error": str(e)}
