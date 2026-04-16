"""
认证相关 Pydantic v2 Schema 定义

包含：
- LoginRequest: 登录请求体
- TokenResponse: 登录/刷新成功的响应体
- UserCreate: 创建用户请求体
- TokenPayload: JWT payload 解码结果
"""

from __future__ import annotations

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """登录请求体。"""

    username: str
    password: str


class TokenResponse(BaseModel):
    """登录/刷新 Token 的响应体。"""

    access_token: str
    refresh_token: str
    # OAuth2 规范的 token_type 固定为 bearer
    token_type: str = "bearer"
    # access_token 有效期（秒），= 30 * 60
    expires_in: int = 30 * 60


class UserCreate(BaseModel):
    """创建用户请求体。"""

    username: str
    password: str
    # 默认角色为查看者，可指定为 admin
    role: str = "viewer"


class TokenPayload(BaseModel):
    """JWT payload 解码后的数据结构。"""

    # 用户 ID（UUID 字符串）
    sub: str
    # 用户角色：admin 或 viewer
    role: str
    # 用户有权访问的 client_id 列表（UUID 字符串）
    client_ids: list[str]
    # 过期时间戳（Unix epoch 秒）
    exp: int
    # token 类型：access 或 refresh
    type: str
