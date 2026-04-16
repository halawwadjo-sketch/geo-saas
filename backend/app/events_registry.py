"""
事件处理器注册表 — 全局事件订阅配置

在应用启动时调用 register_all_handlers() 完成全部事件订阅。
各模块的具体 handler 在此集中注册，便于追踪全局事件流。
"""
from __future__ import annotations

import logging
from typing import Any

from app.events import (
    EVENT_CLIENT_CREATED,
    EVENT_CLIENT_ONBOARDED,
    EVENT_COLLECTION_COMPLETED,
    EVENT_COLLECTION_FAILED,
    EVENT_SCORE_UPDATED,
    event_bus,
)

logger = logging.getLogger("app.events_registry")


# ─── Handler 占位实现（Step 5+ 逐步替换为真实实现）──────────────────────────────

async def _on_client_created(payload: dict[str, Any]) -> None:
    """客户创建事件处理器：触发初始化采集任务。"""
    client_id = payload.get("client_id")
    logger.info("处理 client.created 事件：client_id=%s", client_id)
    # TODO: Step 6 实现后替换为实际采集触发逻辑


async def _on_client_onboarded(payload: dict[str, Any]) -> None:
    """客户入驻完成事件处理器：触发首次全量采集。"""
    client_id = payload.get("client_id")
    logger.info("处理 client.onboarded 事件：client_id=%s", client_id)
    # TODO: Step 6 实现后替换


async def _on_collection_completed(payload: dict[str, Any]) -> None:
    """采集完成事件处理器：触发评分计算。"""
    client_id = payload.get("client_id")
    collection_id = payload.get("collection_id")
    logger.info(
        "处理 collection.completed 事件：client_id=%s collection_id=%s",
        client_id,
        collection_id,
    )
    # TODO: Step 5 评分服务实现后替换


async def _on_collection_failed(payload: dict[str, Any]) -> None:
    """采集失败事件处理器：记录错误，更新客户状态。"""
    client_id = payload.get("client_id")
    error = payload.get("error")
    logger.warning(
        "处理 collection.failed 事件：client_id=%s error=%s",
        client_id,
        error,
    )


async def _on_score_updated(payload: dict[str, Any]) -> None:
    """评分更新事件处理器：触发诊断分析。"""
    client_id = payload.get("client_id")
    logger.info("处理 score.updated 事件：client_id=%s", client_id)
    # TODO: Step 5 诊断服务实现后替换


def register_all_handlers() -> None:
    """注册所有事件处理器。在应用启动时调用一次。"""
    event_bus.subscribe(EVENT_CLIENT_CREATED, _on_client_created)
    event_bus.subscribe(EVENT_CLIENT_ONBOARDED, _on_client_onboarded)
    event_bus.subscribe(EVENT_COLLECTION_COMPLETED, _on_collection_completed)
    event_bus.subscribe(EVENT_COLLECTION_FAILED, _on_collection_failed)
    event_bus.subscribe(EVENT_SCORE_UPDATED, _on_score_updated)

    logger.info("事件处理器注册完成：已注册 5 个核心处理器")
