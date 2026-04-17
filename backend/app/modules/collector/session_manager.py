"""
Playwright 浏览器会话管理器

管理浏览器 context、cookie 复用和账号轮转。
session 文件存储在 ~/.geo_saas/sessions/{engine}/ 目录，JSON 格式。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, Page, Playwright

logger = logging.getLogger("app.collector.session_manager")


class SessionManager:
    """管理 Playwright 浏览器 context 和 cookie。"""

    def __init__(self, storage_dir: str = "~/.geo_saas/sessions") -> None:
        self._storage_dir = Path(storage_dir).expanduser()
        self._storage_dir.mkdir(parents=True, exist_ok=True)
        # 每个引擎当前使用的账号索引
        self._account_index: dict[str, int] = {}

    def _engine_dir(self, engine: str) -> Path:
        """获取引擎对应的 session 存储目录。"""
        engine_dir = self._storage_dir / engine
        engine_dir.mkdir(parents=True, exist_ok=True)
        return engine_dir

    def _cookie_file(self, engine: str) -> Path:
        """获取引擎对应的 cookie 文件路径。"""
        return self._engine_dir(engine) / "cookies.json"

    def _load_cookies(self, engine: str) -> list[dict[str, Any]]:
        """从磁盘加载 cookie。"""
        cookie_file = self._cookie_file(engine)
        if cookie_file.exists():
            try:
                data = json.loads(cookie_file.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("加载 %s cookie 失败: %s", engine, exc)
        return []

    async def get_authenticated_context(
        self,
        engine: str,
        playwright: Playwright,
    ) -> BrowserContext:
        """
        获取已认证的浏览器 context，优先复用 cookie。

        流程：
        1. 尝试从磁盘加载已保存的 cookie
        2. 创建浏览器 context 并注入 cookie
        3. 如果无已保存 cookie，创建空 context（需后续手动登录）
        """
        browser = await playwright.chromium.launch(headless=True)
        cookies = self._load_cookies(engine)

        if cookies:
            context = await browser.new_context()
            await context.add_cookies(cookies)
            logger.info("复用已保存的 %s cookie（共 %d 条）", engine, len(cookies))
        else:
            context = await browser.new_context()
            logger.info("无已保存的 %s cookie，创建空 context", engine)

        return context

    async def check_login_status(self, page: Page) -> bool:
        """
        检查当前页面是否已登录。

        通过检测页面上是否存在「登录」按钮来判断：
        - 存在登录按钮 → 未登录
        - 不存在登录按钮 → 已登录
        """
        try:
            login_btn = await page.query_selector(
                "text=登录, text=Sign in, [class*='login'], [class*='sign-in']"
            )
            return login_btn is None
        except Exception as exc:
            logger.warning("检查登录状态失败: %s", exc)
            return False

    async def save_session(self, context: BrowserContext, engine: str) -> None:
        """保存 cookie 到磁盘。"""
        try:
            cookies = await context.cookies()
            cookie_file = self._cookie_file(engine)
            cookie_file.write_text(
                json.dumps(cookies, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logger.info("已保存 %s cookie（共 %d 条）", engine, len(cookies))
        except Exception as exc:
            logger.error("保存 %s session 失败: %s", engine, exc)

    def _get_accounts(self, engine: str) -> list[str]:
        """从配置中获取账号池列表。"""
        try:
            from app.config import settings  # noqa: PLC0415

            if engine == "doubao":
                raw = getattr(settings, "DOUBAO_ACCOUNTS", "")
            elif engine == "tongyi":
                raw = getattr(settings, "TONGYI_ACCOUNTS", "")
            else:
                raw = ""

            if not raw:
                return []
            return [a.strip() for a in raw.split(",") if a.strip()]
        except Exception:
            return []

    async def rotate_account(self, engine: str) -> str | None:
        """
        账号轮转：从配置的账号池中选择下一个账号。
        返回下一个账号标识符，无可用账号返回 None。
        """
        accounts = self._get_accounts(engine)
        if not accounts:
            logger.warning("引擎 %s 无可用账号池", engine)
            return None

        current_idx = self._account_index.get(engine, -1)
        next_idx = (current_idx + 1) % len(accounts)
        self._account_index[engine] = next_idx

        account = accounts[next_idx]
        logger.info("引擎 %s 轮转到账号: %s（索引 %d）", engine, account, next_idx)
        return account
