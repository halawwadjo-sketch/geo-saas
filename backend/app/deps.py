"""
多租户依赖注入模块

提供：
- get_current_client_session: 验证用户对指定 client_id 的访问权限，返回已设置 RLS 的 AsyncSession
- require_admin: 仅允许 admin 角色访问的依赖
"""

from __future__ import annotations

from typing import AsyncGenerator
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import get_current_user
from app.database import get_session
from app.schemas.auth import TokenPayload


async def get_current_client_session(
    client_id: UUID,
    user: TokenPayload = Depends(get_current_user),
) -> AsyncGenerator[AsyncSession, None]:
    """
    多租户会话依赖：验证用户对指定 client_id 的访问权限，并返回已配置 RLS 的 AsyncSession。

    权限规则：
    - admin 角色：直接允许访问所有 client，以 is_admin=True 方式建立 session（绕过 RLS）
    - viewer 角色：检查 client_id 是否在 user.client_ids 列表中；
      不在列表中则返回 403

    参数：
    - client_id: 路径参数或查询参数中的 Client UUID
    - user: 由 get_current_user 解码的 JWT payload

    Yields：
    - 已设置 RLS 变量的 AsyncSession

    抛出：
    - HTTPException(403): viewer 尝试访问无权限的 client
    """
    client_id_str = str(client_id)

    if user.role == "admin":
        # admin 绕过 RLS，以 is_admin=True 模式建立 session
        async for session in get_session(client_id=client_id, is_admin=True):
            yield session
    else:
        # viewer 需要检查 client_id 是否在授权列表中
        if client_id_str not in (user.client_ids or []):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权访问 client_id={client_id_str}",
            )
        # 以租户隔离模式建立 session（RLS 限定到指定 client）
        async for session in get_session(client_id=client_id, is_admin=False):
            yield session


async def require_admin(
    user: TokenPayload = Depends(get_current_user),
) -> TokenPayload:
    """
    管理员权限守卫：仅允许 admin 角色访问。

    参数：
    - user: 由 get_current_user 解码的 JWT payload

    返回：
    - 当前用户的 TokenPayload（仅 admin 角色）

    抛出：
    - HTTPException(403): 非 admin 角色访问时
    """
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="此操作仅限管理员（admin）角色",
        )
    return user
