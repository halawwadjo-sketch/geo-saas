"""
报告访问日志模型 — 对应数据库 report_access_logs 表

记录分享报告的访问日志，包含访问页面、设备类型和停留时长。
此表不含 client_id，不受 RLS 约束。
"""

from __future__ import annotations

from sqlalchemy import Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class ReportAccessLog(TimestampMixin, Base):
    """
    报告访问日志实体。

    字段：
    - share_token: 分享令牌（用于关联 share_links.token，非外键）
    - page: 访问页面路径
    - device_type: 设备类型（可选）
    - duration_seconds: 停留时长秒数（可选）
    """

    __tablename__ = "report_access_logs"

    # 分享令牌 — 用于关联 share_links.token，非外键
    share_token: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # 访问页面路径
    page: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    # 设备类型 — 可选
    device_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    # 停留时长秒数 — 可选
    duration_seconds: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"<ReportAccessLog id={self.id} token={self.share_token!r} page={self.page!r}>"
