"""
LLM 客户端 — OpenAI 兼容接口（配置从 system_configs 动态读取，支持热改）

封装 OpenAI SDK，支持：
- 单轮对话（chat）
- JSON 模式对话（chat_json）
- 每次调用从 SystemConfigService 读取最新 base_url/api_key/model（TTL 30s）
- 管理员通过 UI 修改 LLM 中转站配置后，无需重启服务即可生效
"""
from __future__ import annotations

import json
import logging
from typing import Any

from openai import OpenAI

from app.config import settings
from app.core.system_config import system_config_service
from app.database import get_service_session

logger = logging.getLogger("app.core.llm")


class LLMNotConfiguredError(RuntimeError):
    """LLM 未配置（enabled=False 或 api_key 为空）时抛出。"""


class LLMClient:
    """
    OpenAI 兼容 LLM 客户端。

    与旧版不同：
    - 不在 __init__ 创建 OpenAI 实例，改为每次调用按当前配置创建
    - 配置来源优先级：DB (system_configs.llm) > 环境变量 (settings.LLM_*)
    - DB 中 enabled=False 或 api_key 为空 → 抛 LLMNotConfiguredError
    """

    async def _load_config(self) -> dict[str, Any]:
        """
        读取当前 LLM 配置（DB 优先，环境变量兜底）。

        返回合并后的 dict：{base_url, api_key, model, max_tokens, temperature, enabled}。
        """
        async with get_service_session() as session:
            cfg = await system_config_service.get_config(session, "llm")

        # 环境变量兜底（DB 字段为空时用 settings）
        merged = {
            "base_url": cfg.get("base_url") or settings.LLM_BASE_URL,
            "api_key": cfg.get("api_key") or settings.LLM_API_KEY,
            "model": cfg.get("model") or settings.LLM_MODEL,
            "max_tokens": int(cfg.get("max_tokens") or 2000),
            "temperature": float(cfg.get("temperature") or 0.7),
            "enabled": bool(cfg.get("enabled", False)),
        }
        return merged

    def _build_client(self, cfg: dict[str, Any]) -> OpenAI:
        """基于当前配置构建 OpenAI 客户端实例。"""
        if not cfg.get("enabled"):
            raise LLMNotConfiguredError(
                "LLM 未启用，请在系统配置中设置 enabled=true 并填入 api_key"
            )
        if not cfg.get("api_key"):
            raise LLMNotConfiguredError("LLM api_key 为空，请先在系统配置中填写")
        return OpenAI(
            base_url=cfg["base_url"],
            api_key=cfg["api_key"],
        )

    async def chat(
        self,
        system: str,
        user: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        """
        单轮对话。

        max_tokens / temperature 为 None 时使用 DB 配置的默认值。
        """
        cfg = await self._load_config()
        client = self._build_client(cfg)

        response = client.chat.completions.create(
            model=cfg["model"],
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens if max_tokens is not None else cfg["max_tokens"],
            temperature=(
                temperature if temperature is not None else cfg["temperature"]
            ),
        )
        content = response.choices[0].message.content or ""
        logger.debug(
            "LLM 调用完成：model=%s tokens=%d",
            cfg["model"],
            response.usage.total_tokens if response.usage else 0,
        )
        return content

    async def chat_json(
        self,
        system: str,
        user: str,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        """
        JSON 模式对话，返回解析后的字典。
        模型返回无效 JSON 时抛 ValueError。
        """
        response_text = await self.chat(
            system=system + "\n请以 JSON 格式返回结果。",
            user=user,
            max_tokens=max_tokens,
            temperature=0.1,  # JSON 模式降低随机性
        )
        text = response_text.strip()
        # 处理 ```json ... ``` 包裹
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(
                f"LLM 返回无效 JSON：{e}，原始内容：{response_text[:200]}"
            ) from e


# 全局单例（无状态，安全复用）
llm_client = LLMClient()
