"""
应用配置模块 — 从环境变量加载所有配置项

使用 pydantic-settings 的 BaseSettings，支持：
- 从 .env 文件自动加载
- 环境变量覆盖
- 类型验证和默认值
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置，从环境变量读取。"""

    model_config = SettingsConfigDict(
        # 从项目根目录的 .env 文件加载
        env_file=".env",
        env_file_encoding="utf-8",
        # 忽略额外的环境变量（不抛出错误）
        extra="ignore",
        # 环境变量名大小写不敏感
        case_sensitive=False,
    )

    # ─── 数据库配置 ────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://geo_user:geo_password@localhost:5432/geo_saas"

    # ─── Redis 配置 ────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ─── JWT / 认证配置 ────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ─── LLM 配置（兜底值；运行时优先从 system_configs 表读取） ─────────────────
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""  # 留空：由 admin UI 热配置到 system_configs 表
    LLM_MODEL: str = "gpt-4o-mini"

    # ─── CORS 配置 ─────────────────────────────────────────────────────────────
    # 支持两种格式：
    #   1. JSON 数组字符串：'["http://localhost:3000","http://localhost:5173"]'
    #   2. 逗号分隔字符串：'http://localhost:3000,http://localhost:5173'
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # ─── 应用配置 ──────────────────────────────────────────────────────────────
    APP_ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # ─── 速率限制 ──────────────────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 60

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: Any) -> list[str]:
        """解析 ALLOWED_ORIGINS 环境变量，支持 JSON 数组和逗号分隔字符串两种格式。"""
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            value = value.strip()
            # 尝试解析 JSON 数组格式
            if value.startswith("["):
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, list):
                        return [str(origin).strip() for origin in parsed]
                except json.JSONDecodeError:
                    pass
            # 回退到逗号分隔格式
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return []

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """确保日志级别为合法值。"""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.upper()
        if upper not in valid_levels:
            raise ValueError(f"LOG_LEVEL 必须是 {valid_levels} 之一，当前值：{value!r}")
        return upper

    @property
    def is_development(self) -> bool:
        """是否为开发环境。"""
        return self.APP_ENV.lower() == "development"

    @property
    def is_production(self) -> bool:
        """是否为生产环境。"""
        return self.APP_ENV.lower() == "production"


# 单例 settings 对象，模块导入时初始化
# 测试时可通过 dependency_overrides 替换
settings = Settings()
