"""
豆包 AI 搜索采集适配器

使用 Playwright 驱动浏览器访问豆包搜索页，
输入关键词并提取 AI 回答文本和引用来源。
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from app.modules.collector.base import (
    AdapterStatus,
    RawSearchResult,
    SearchAdapter,
    SourceRef,
)
from app.modules.collector.session_manager import SessionManager

logger = logging.getLogger("app.collector.doubao")

# 截图保存目录
SCREENSHOT_DIR = Path("/tmp/geo_saas_screenshots")


class DoubaoAdapter(SearchAdapter):
    """
    豆包 AI 搜索采集适配器。

    流程：
    1. 打开豆包搜索页 (https://www.doubao.com/chat/)
    2. 输入关键词（含位置信息时拼接："{keyword} {location}"）
    3. 等待 AI 回答完成（检测流式输出停止）
    4. 提取回答文本和引用来源
    5. 截图保存
    """

    engine_name = "doubao"

    # 豆包搜索 URL
    BASE_URL = "https://www.doubao.com/chat/"

    # CSS 选择器（基于豆包当前 DOM，注意可能变化）
    ANSWER_SELECTOR = "[class*='markdown'], [class*='answer'], [data-testid*='message']"
    INPUT_SELECTOR = "textarea, [contenteditable='true']"

    # 超时配置（毫秒）
    QUERY_TIMEOUT_MS = 60_000
    # 流式输出停止检测间隔（秒）
    STREAM_CHECK_INTERVAL = 2.0

    def __init__(self, session_manager: SessionManager | None = None) -> None:
        self._session_manager = session_manager or SessionManager()

    async def query(self, keyword: str, location: str | None = None) -> RawSearchResult:
        """执行搜索，返回原始结果。"""
        query_text = f"{keyword} {location}" if location else keyword
        now_iso = datetime.now(timezone.utc).isoformat()

        try:
            from playwright.async_api import async_playwright  # noqa: PLC0415

            async with async_playwright() as pw:
                context = await self._session_manager.get_authenticated_context(
                    engine=self.engine_name,
                    playwright=pw,
                )
                page = await context.new_page()

                try:
                    # 1. 打开豆包搜索页
                    await page.goto(self.BASE_URL, wait_until="domcontentloaded")

                    # 2. 输入关键词
                    input_el = await page.wait_for_selector(
                        self.INPUT_SELECTOR, timeout=10_000
                    )
                    if input_el is None:
                        return RawSearchResult(
                            engine=self.engine_name,
                            keyword=keyword,
                            location=location,
                            raw_text="",
                            collected_at=now_iso,
                            success=False,
                            error_message="未找到输入框",
                        )

                    await input_el.fill(query_text)
                    await page.keyboard.press("Enter")

                    # 3. 等待 AI 回答完成（检测流式输出停止）
                    await page.wait_for_selector(
                        self.ANSWER_SELECTOR, timeout=self.QUERY_TIMEOUT_MS
                    )
                    # 等待流式输出稳定：连续两次内容相同则认为输出完成
                    prev_text = ""
                    stabilized = False
                    import asyncio  # noqa: PLC0415

                    for _ in range(30):  # 最多等待 60 秒
                        await asyncio.sleep(self.STREAM_CHECK_INTERVAL)
                        elements = await page.query_selector_all(self.ANSWER_SELECTOR)
                        current_text = ""
                        for el in elements:
                            text = await el.inner_text()
                            current_text += text + "\n"
                        current_text = current_text.strip()

                        if current_text and current_text == prev_text:
                            stabilized = True
                            break
                        prev_text = current_text

                    # 流未稳定 → 视为采集失败（数据可能不完整，不应污染下游分析）
                    if not stabilized:
                        logger.warning(
                            "豆包流式输出未在 60s 内稳定 keyword=%s len=%d",
                            keyword,
                            len(prev_text),
                        )
                        return RawSearchResult(
                            engine=self.engine_name,
                            keyword=keyword,
                            location=location,
                            raw_text=prev_text or "",
                            collected_at=now_iso,
                            success=False,
                            error_message="stream_not_stabilized",
                        )

                    # 4. 提取回答文本
                    raw_text = prev_text or ""

                    # 提取引用来源
                    sources = await self._extract_sources(page)

                    # 5. 截图保存
                    screenshot_path = await self._take_screenshot(
                        page, keyword
                    )

                    # 保存 session
                    await self._session_manager.save_session(context, self.engine_name)

                    return RawSearchResult(
                        engine=self.engine_name,
                        keyword=keyword,
                        location=location,
                        raw_text=raw_text,
                        sources=sources,
                        screenshot_path=screenshot_path,
                        collected_at=now_iso,
                        success=True,
                    )

                finally:
                    await page.close()
                    await context.close()

        except Exception as exc:
            logger.error("豆包采集失败 keyword=%s: %s", keyword, exc)
            return RawSearchResult(
                engine=self.engine_name,
                keyword=keyword,
                location=location,
                raw_text="",
                collected_at=now_iso,
                success=False,
                error_message=str(exc),
            )

    async def _extract_sources(self, page: object) -> list[SourceRef]:
        """从页面提取引用来源链接。"""
        sources: list[SourceRef] = []
        try:
            # 尝试提取引用来源链接（选择器可能需要根据实际 DOM 调整）
            links = await page.query_selector_all(  # type: ignore[union-attr]
                "a[href*='http'], [class*='source'] a, [class*='reference'] a"
            )
            for link in links:
                href = await link.get_attribute("href") or ""
                title = await link.inner_text() or ""
                if href and href.startswith("http"):
                    # 从 URL 提取域名
                    domain = re.sub(r"^https?://([^/]+).*$", r"\1", href)
                    sources.append(SourceRef(url=href, title=title.strip(), domain=domain))
        except Exception as exc:
            logger.warning("提取引用来源失败: %s", exc)
        return sources

    async def _take_screenshot(self, page: object, keyword: str) -> str | None:
        """截图保存到本地文件。"""
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            # 清理关键词中的特殊字符用于文件名
            safe_keyword = re.sub(r'[\\/:*?"<>|]', "_", keyword)[:50]
            filename = f"{timestamp}_{safe_keyword}.png"
            filepath = SCREENSHOT_DIR / filename
            await page.screenshot(path=str(filepath), full_page=True)  # type: ignore[union-attr]
            logger.info("截图已保存: %s", filepath)
            return str(filepath)
        except Exception as exc:
            logger.warning("截图失败: %s", exc)
            return None

    async def health_check(self) -> AdapterStatus:
        """
        检查豆包适配器健康状态。

        简化实现：尝试访问豆包首页，根据响应判断状态。
        生产环境应基于最近24h成功率计算。
        """
        try:
            from playwright.async_api import async_playwright  # noqa: PLC0415

            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                page = await browser.new_page()
                try:
                    response = await page.goto(
                        self.BASE_URL,
                        wait_until="domcontentloaded",
                        timeout=15_000,
                    )
                    if response and response.ok:
                        return AdapterStatus.healthy
                    return AdapterStatus.degraded
                finally:
                    await page.close()
                    await browser.close()
        except Exception as exc:
            logger.error("豆包健康检查失败: %s", exc)
            return AdapterStatus.offline
