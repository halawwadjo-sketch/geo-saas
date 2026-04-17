"""
通义千问适配器

优先走 Qwen API（更稳定），失败时 Playwright 兜底。
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.modules.collector.base import (
    AdapterStatus,
    RawSearchResult,
    SearchAdapter,
    SourceRef,
)
from app.modules.collector.session_manager import SessionManager

logger = logging.getLogger("app.collector.tongyi")

# 截图保存目录
SCREENSHOT_DIR = Path("/tmp/geo_saas_screenshots")


class TongyiAdapter(SearchAdapter):
    """
    通义千问适配器。
    优先走 Qwen API（更稳定），失败时 Playwright 兜底。
    """

    engine_name = "tongyi"

    # 通义千问 API（DashScope 兼容模式）
    TONGYI_API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    # 通义千问搜索页（Playwright 兜底）
    TONGYI_SEARCH_URL = "https://tongyi.aliyun.com/qianwen/"

    # CSS 选择器
    ANSWER_SELECTOR = "[class*='markdown'], [class*='answer'], [class*='message-content']"
    INPUT_SELECTOR = "textarea, [contenteditable='true']"

    # 超时配置
    QUERY_TIMEOUT_MS = 60_000

    def __init__(self, session_manager: SessionManager | None = None) -> None:
        self._session_manager = session_manager or SessionManager()

    async def query(self, keyword: str, location: str | None = None) -> RawSearchResult:
        """优先 API，失败降级 Playwright。"""
        try:
            result = await self._query_via_api(keyword, location)
            if result.success:
                return result
            logger.warning("通义 API 查询失败，降级到 Playwright: %s", result.error_message)
        except Exception as exc:
            logger.warning("通义 API 异常，降级到 Playwright: %s", exc)

        return await self._query_via_playwright(keyword, location)

    async def _query_via_api(
        self, keyword: str, location: str | None
    ) -> RawSearchResult:
        """通过 Qwen API 查询（使用 llm_client 的底层 OpenAI 兼容接口）。"""
        now_iso = datetime.now(timezone.utc).isoformat()
        query_text = f"{keyword} {location}" if location else keyword

        try:
            from app.config import settings  # noqa: PLC0415

            # 使用 OpenAI 兼容接口调用 DashScope
            from openai import AsyncOpenAI  # noqa: PLC0415

            client = AsyncOpenAI(
                base_url=self.TONGYI_API_URL,
                api_key=settings.LLM_API_KEY,
            )

            response = await client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个搜索助手，请回答用户的搜索问题。",
                    },
                    {"role": "user", "content": query_text},
                ],
                max_tokens=2000,
                temperature=0.7,
            )

            raw_text = ""
            if response.choices:
                raw_text = response.choices[0].message.content or ""

            return RawSearchResult(
                engine=self.engine_name,
                keyword=keyword,
                location=location,
                raw_text=raw_text,
                collected_at=now_iso,
                success=bool(raw_text),
                error_message=None if raw_text else "API 返回空文本",
            )

        except Exception as exc:
            logger.error("通义 API 查询失败: %s", exc)
            return RawSearchResult(
                engine=self.engine_name,
                keyword=keyword,
                location=location,
                raw_text="",
                collected_at=now_iso,
                success=False,
                error_message=f"API 错误: {exc}",
            )

    async def _query_via_playwright(
        self, keyword: str, location: str | None
    ) -> RawSearchResult:
        """Playwright 兜底采集。"""
        query_text = f"{keyword} {location}" if location else keyword
        now_iso = datetime.now(timezone.utc).isoformat()

        try:
            from playwright.async_api import async_playwright  # noqa: PLC0415
            import asyncio  # noqa: PLC0415

            async with async_playwright() as pw:
                context = await self._session_manager.get_authenticated_context(
                    engine=self.engine_name,
                    playwright=pw,
                )
                page = await context.new_page()

                try:
                    # 打开通义千问搜索页
                    await page.goto(
                        self.TONGYI_SEARCH_URL, wait_until="domcontentloaded"
                    )

                    # 输入关键词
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

                    # 等待 AI 回答完成
                    await page.wait_for_selector(
                        self.ANSWER_SELECTOR, timeout=self.QUERY_TIMEOUT_MS
                    )

                    # 等待流式输出稳定
                    prev_text = ""
                    for _ in range(30):
                        await asyncio.sleep(2.0)
                        elements = await page.query_selector_all(self.ANSWER_SELECTOR)
                        current_text = ""
                        for el in elements:
                            text = await el.inner_text()
                            current_text += text + "\n"
                        current_text = current_text.strip()

                        if current_text and current_text == prev_text:
                            break
                        prev_text = current_text

                    raw_text = prev_text or ""

                    # 提取引用来源
                    sources = await self._extract_sources(page)

                    # 截图保存
                    screenshot_path = await self._take_screenshot(page, keyword)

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
            logger.error("通义 Playwright 采集失败 keyword=%s: %s", keyword, exc)
            return RawSearchResult(
                engine=self.engine_name,
                keyword=keyword,
                location=location,
                raw_text="",
                collected_at=now_iso,
                success=False,
                error_message=str(exc),
            )

    async def _extract_sources(self, page: Any) -> list[SourceRef]:
        """从页面提取引用来源链接。"""
        sources: list[SourceRef] = []
        try:
            links = await page.query_selector_all(
                "a[href*='http'], [class*='source'] a, [class*='reference'] a"
            )
            for link in links:
                href = await link.get_attribute("href") or ""
                title = await link.inner_text() or ""
                if href and href.startswith("http"):
                    domain = re.sub(r"^https?://([^/]+).*$", r"\1", href)
                    sources.append(SourceRef(url=href, title=title.strip(), domain=domain))
        except Exception as exc:
            logger.warning("提取引用来源失败: %s", exc)
        return sources

    async def _take_screenshot(self, page: Any, keyword: str) -> str | None:
        """截图保存到本地文件。"""
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            safe_keyword = re.sub(r'[\\/:*?"<>|]', "_", keyword)[:50]
            filename = f"{timestamp}_{safe_keyword}.png"
            filepath = SCREENSHOT_DIR / filename
            await page.screenshot(path=str(filepath), full_page=True)
            logger.info("截图已保存: %s", filepath)
            return str(filepath)
        except Exception as exc:
            logger.warning("截图失败: %s", exc)
            return None

    async def health_check(self) -> AdapterStatus:
        """
        检查通义千问适配器健康状态。

        优先检查 API 可达性，再检查网页可达性。
        """
        try:
            from app.config import settings  # noqa: PLC0415
            from openai import AsyncOpenAI  # noqa: PLC0415

            client = AsyncOpenAI(
                base_url=self.TONGYI_API_URL,
                api_key=settings.LLM_API_KEY,
            )
            # 发送最简请求检测 API 可用性
            response = await client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
            )
            if response.choices:
                return AdapterStatus.healthy
            return AdapterStatus.degraded

        except Exception as exc:
            logger.warning("通义 API 健康检查失败: %s", exc)
            # API 不可用，尝试检查网页
            try:
                from playwright.async_api import async_playwright  # noqa: PLC0415

                async with async_playwright() as pw:
                    browser = await pw.chromium.launch(headless=True)
                    page = await browser.new_page()
                    try:
                        response = await page.goto(
                            self.TONGYI_SEARCH_URL,
                            wait_until="domcontentloaded",
                            timeout=15_000,
                        )
                        if response and response.ok:
                            return AdapterStatus.degraded
                    finally:
                        await page.close()
                        await browser.close()
            except Exception:
                pass

            return AdapterStatus.offline
