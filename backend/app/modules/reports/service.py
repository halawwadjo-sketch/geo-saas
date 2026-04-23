"""
报告服务 — 创建快照、渲染 HTML/PDF

主要职责：
- create_snapshot: 调用聚合器 → 写入 report_snapshots 表 → emit 事件
- render_html: 用 Jinja2 渲染 weekly_report.html 模板
- render_pdf: 用 weasyprint 将 HTML 转为 PDF 字节流
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy.ext.asyncio import AsyncSession

from app.events import EVENT_REPORT_SNAPSHOT_CREATED, event_bus
from app.models.report_snapshot import ReportSnapshot
from app.modules.reports.aggregator import ReportAggregator

logger = logging.getLogger("app.reports.service")

# Jinja2 模板目录（与本文件同级的 templates/）
_TEMPLATES_DIR = Path(__file__).parent / "templates"

# Jinja2 环境（单例，首次使用时初始化）
_jinja_env: Environment | None = None


def _get_jinja_env() -> Environment:
    """懒加载 Jinja2 环境，避免模块导入时副作用。"""
    global _jinja_env  # noqa: PLW0603
    if _jinja_env is None:
        _jinja_env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=select_autoescape(["html"]),
        )
    return _jinja_env


class ReportService:
    """
    报告服务，提供快照创建、HTML 渲染和 PDF 生成功能。

    所有方法均为静态方法，方便在路由和 Celery 任务中直接调用。
    """

    @staticmethod
    async def create_snapshot(
        client_id: UUID,
        label: str,
        session: AsyncSession,
    ) -> ReportSnapshot:
        """
        创建报告快照。

        步骤：
        1. 调用 ReportAggregator.aggregate_weekly 聚合数据
        2. 将聚合数据写入 report_snapshots 表
        3. emit EVENT_REPORT_SNAPSHOT_CREATED 事件

        参数：
        - client_id: 客户 UUID
        - label: 快照标签（如"2026-W16"）
        - session: 数据库 AsyncSession（已配置 RLS）

        返回：
        - 新创建的 ReportSnapshot 实例
        """
        logger.info(
            "create_snapshot: 开始创建报告快照 client_id=%s label=%r",
            client_id,
            label,
        )

        # 1. 聚合本周数据
        snapshot_data: dict[str, Any] = await ReportAggregator.aggregate_weekly(
            client_id=client_id,
            session=session,
        )

        # 2. 写入数据库
        snapshot = ReportSnapshot(
            client_id=client_id,
            label=label,
            snapshot_data=snapshot_data,
        )
        session.add(snapshot)
        await session.flush()
        await session.refresh(snapshot)

        logger.info(
            "create_snapshot: 快照已写入数据库 snapshot_id=%s",
            snapshot.id,
        )

        # 3. 发布事件
        await event_bus.emit(
            EVENT_REPORT_SNAPSHOT_CREATED,
            {
                "client_id": str(client_id),
                "snapshot_id": str(snapshot.id),
                "label": label,
                "period": snapshot_data.get("period", {}),
            },
            session=session,
        )

        return snapshot

    @staticmethod
    def render_html(snapshot_data: dict[str, Any], client_name: str) -> str:
        """
        将快照数据渲染为 HTML 字符串。

        参数：
        - snapshot_data: ReportAggregator.aggregate_weekly 返回的数据字典
        - client_name: 客户显示名称

        返回：
        - 渲染后的 HTML 字符串
        """
        env = _get_jinja_env()
        template = env.get_template("weekly_report.html")
        html = template.render(
            client_name=client_name,
            period=snapshot_data.get("period", {"start": "", "end": ""}),
            summary=snapshot_data.get("summary", {}),
            scores=snapshot_data.get("scores", []),
            top_issues=snapshot_data.get("top_issues", []),
            keyword_breakdown=snapshot_data.get("keyword_breakdown", []),
        )
        logger.debug("render_html: HTML 渲染完成，长度=%d", len(html))
        return html

    @staticmethod
    def render_pdf(html: str) -> bytes:
        """
        将 HTML 字符串转换为 PDF 字节流。

        依赖 weasyprint。若 weasyprint 未安装，抛出 ImportError 并给出明确提示。

        参数：
        - html: render_html 返回的 HTML 字符串

        返回：
        - PDF 二进制内容
        """
        try:
            from weasyprint import HTML  # noqa: PLC0415
        except ImportError as exc:
            raise ImportError(
                "PDF 生成需要 weasyprint。"
                "请运行 `pip install weasyprint` 并确保系统已安装 Cairo/Pango 依赖。"
                f"原始错误：{exc}"
            ) from exc

        pdf_bytes: bytes = HTML(string=html).write_pdf()
        logger.debug("render_pdf: PDF 生成完成，大小=%d bytes", len(pdf_bytes))
        return pdf_bytes
