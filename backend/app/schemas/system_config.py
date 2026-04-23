"""
系统配置 Pydantic schemas
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    """LLM 中转站配置。"""

    base_url: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI 兼容 API 的 base URL，例如中转站地址",
    )
    api_key: str = Field(default="", description="API Key（写入时生效，读取时返回）")
    model: str = Field(default="gpt-4o-mini", description="模型名称")
    max_tokens: int = Field(default=2000, ge=1, le=32000, description="默认 max_tokens")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="默认温度")
    enabled: bool = Field(default=False, description="是否启用（未启用时 LLM 调用会抛错）")


class LLMConfigResponse(BaseModel):
    """读取 LLM 配置返回（api_key 脱敏）。"""

    base_url: str
    api_key_masked: str = Field(description="api_key 脱敏显示，仅展示末 4 位")
    has_api_key: bool = Field(description="是否已设置 api_key（用于前端判断）")
    model: str
    max_tokens: int
    temperature: float
    enabled: bool


class LLMConfigUpdateRequest(BaseModel):
    """更新 LLM 配置请求。api_key 为空字符串时保留旧值。"""

    base_url: str | None = None
    api_key: str | None = Field(default=None, description="留空表示不修改")
    model: str | None = None
    max_tokens: int | None = Field(default=None, ge=1, le=32000)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    enabled: bool | None = None


class SystemConfigResponse(BaseModel):
    """通用系统配置响应。"""

    key: str
    value: dict[str, Any]
