"""
系统配置服务 — DB 存储 + 进程内 TTL 缓存

典型用例：LLM 中转站配置热更新。
- 读：缓存 TTL=30s，超时自动重读 DB
- 写：立即失效缓存，下次读就拿到新值
- 无需重启 Celery worker 和 FastAPI 进程
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_config import SystemConfig

logger = logging.getLogger("app.core.system_config")

# ─── 默认值 ─────────────────────────────────────────────────────────────────
# 当 DB 无记录或 key 缺失时使用。配置页可覆盖。
DEFAULT_LLM_CONFIG: dict[str, Any] = {
    "base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "gpt-4o-mini",
    "max_tokens": 2000,
    "temperature": 0.7,
    "enabled": False,
}

# 缓存 TTL：30 秒（管理员改完配置后最多 30s 全系统生效）
CACHE_TTL_SECONDS = 30

# 已知配置 key 及其默认值（用于首次读取时自动插入）
KNOWN_CONFIG_KEYS: dict[str, dict[str, Any]] = {
    "llm": DEFAULT_LLM_CONFIG,
}


@dataclass
class _CacheEntry:
    value: dict[str, Any]
    fetched_at: float = field(default_factory=time.monotonic)

    def is_expired(self) -> bool:
        return (time.monotonic() - self.fetched_at) > CACHE_TTL_SECONDS


class SystemConfigService:
    """
    系统配置读写服务。

    用法：
        cfg = await system_config_service.get_config(session, "llm")
        await system_config_service.update_config(session, "llm", new_value)
    """

    def __init__(self) -> None:
        self._cache: dict[str, _CacheEntry] = {}

    def invalidate(self, key: str | None = None) -> None:
        """清空缓存。key=None 时清全部。"""
        if key is None:
            self._cache.clear()
            logger.debug("SystemConfig 缓存已全部清空")
        else:
            self._cache.pop(key, None)
            logger.debug("SystemConfig 缓存已失效：key=%s", key)

    async def get_config(
        self,
        session: AsyncSession,
        key: str,
    ) -> dict[str, Any]:
        """
        读取配置。命中缓存即返回；未命中或过期则查 DB，不存在则写入默认值。

        返回的是 dict 的浅拷贝，调用方可安全修改而不污染缓存。
        """
        cached = self._cache.get(key)
        if cached is not None and not cached.is_expired():
            return dict(cached.value)

        # 缓存未命中 / 已过期 → 查 DB
        result = await session.execute(
            select(SystemConfig).where(SystemConfig.key == key)
        )
        row = result.scalar_one_or_none()

        if row is None:
            # DB 无记录 → 写入默认值
            default = KNOWN_CONFIG_KEYS.get(key, {})
            stmt = pg_insert(SystemConfig).values(
                key=key,
                value=default,
                description=f"auto-created default for {key}",
            ).on_conflict_do_nothing(index_elements=["key"])
            await session.execute(stmt)
            await session.flush()
            value = dict(default)
        else:
            value = dict(row.value or {})

        self._cache[key] = _CacheEntry(value=value)
        return dict(value)

    async def update_config(
        self,
        session: AsyncSession,
        key: str,
        value: dict[str, Any],
    ) -> dict[str, Any]:
        """
        更新配置。使用 upsert，立即失效缓存。
        """
        stmt = (
            pg_insert(SystemConfig)
            .values(key=key, value=value)
            .on_conflict_do_update(
                index_elements=["key"],
                set_={"value": value},
            )
        )
        await session.execute(stmt)
        await session.flush()
        self.invalidate(key)
        logger.info("SystemConfig 已更新：key=%s", key)
        return dict(value)


# 全局单例（跨请求共享缓存）
system_config_service = SystemConfigService()
