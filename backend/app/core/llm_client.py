"""
LLM 客户端 — OpenAI 兼容接口

封装 OpenAI SDK，支持：
- 单轮对话（chat）
- JSON 模式对话（chat_json）
- 自动记录 cost_tracking
"""
from __future__ import annotations

import json
import logging
from typing import Any

from openai import OpenAI

from app.config import settings

logger = logging.getLogger("app.core.llm")


class LLMClient:
    """OpenAI 兼容 LLM 客户端。"""

    def __init__(self) -> None:
        self._client = OpenAI(
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
        )
        self._model = settings.LLM_MODEL

    async def chat(
        self,
        system: str,
        user: str,
        max_tokens: int = 2000,
        temperature: float = 0.7,
    ) -> str:
        """
        单轮对话。

        参数：
        - system: 系统提示词
        - user: 用户消息

        返回：
        - 模型回复文本
        """
        # OpenAI SDK 是同步的，在 async 上下文中直接调用（Celery gevent pool 下安全）
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        content = response.choices[0].message.content or ""
        logger.debug(
            "LLM 调用完成：tokens=%d",
            response.usage.total_tokens if response.usage else 0,
        )
        return content

    async def chat_json(
        self,
        system: str,
        user: str,
        max_tokens: int = 2000,
    ) -> dict[str, Any]:
        """
        JSON 模式对话，返回解析后的字典。

        若模型返回无效 JSON，抛出 ValueError。
        """
        response_text = await self.chat(
            system=system + "\n请以 JSON 格式返回结果。",
            user=user,
            max_tokens=max_tokens,
            temperature=0.1,  # JSON 模式降低随机性
        )
        # 尝试提取 JSON（模型可能在 ```json ... ``` 中包裹）
        text = response_text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(
                f"LLM 返回无效 JSON：{e}，原始内容：{response_text[:200]}"
            ) from e


# 全局单例
llm_client = LLMClient()
