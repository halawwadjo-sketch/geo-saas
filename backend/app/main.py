"""
FastAPI 应用入口 — GEO SaaS 后端

功能：
- FastAPI 应用实例化和配置
- 结构化 JSON 日志配置（logging.config.dictConfig）
- CORS 中间件（从 ALLOWED_ORIGINS 读取白名单）
- 健康检查端点 GET /health
"""

from __future__ import annotations

import logging
import logging.config
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text as sa_text

from app.config import settings
from app.deps import require_admin
from app.schemas.auth import TokenPayload

# ─── 结构化 JSON 日志配置 ──────────────────────────────────────────────────────

LOGGING_CONFIG: dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        # JSON 格式：适合生产环境日志采集（ELK/Loki 等）
        # TODO: Step 后续替换为 python-json-logger，当前手动拼接字符串
        #       存在 JSON 注入风险（message 字段若含引号会破坏 JSON 结构）
        "json": {
            "()": "logging.Formatter",
            "fmt": (
                '{"time": "%(asctime)s", "level": "%(levelname)s", '
                '"logger": "%(name)s", "module": "%(module)s", '
                '"function": "%(funcName)s", "line": %(lineno)d, '
                '"message": "%(message)s"}'
            ),
            "datefmt": "%Y-%m-%dT%H:%M:%S%z",
        },
        # 控制台格式：开发环境可读性更好
        "console": {
            "format": "%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d - %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        # 标准输出处理器（容器日志由 Docker 收集）
        "stdout": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            # 开发环境用可读格式，生产环境用 JSON 格式
            "formatter": "console" if settings.is_development else "json",
        },
    },
    "loggers": {
        # 应用主日志
        "app": {
            "handlers": ["stdout"],
            "level": settings.LOG_LEVEL,
            "propagate": False,
        },
        # uvicorn 访问日志
        "uvicorn.access": {
            "handlers": ["stdout"],
            "level": "INFO",
            "propagate": False,
        },
        # uvicorn 错误日志
        "uvicorn.error": {
            "handlers": ["stdout"],
            "level": "WARNING",
            "propagate": False,
        },
        # SQLAlchemy 日志（开发环境显示 SQL，生产环境关闭）
        "sqlalchemy.engine": {
            "handlers": ["stdout"],
            "level": "DEBUG" if settings.is_development else "WARNING",
            "propagate": False,
        },
        # Celery 日志
        "celery": {
            "handlers": ["stdout"],
            "level": settings.LOG_LEVEL,
            "propagate": False,
        },
    },
    # 根日志器配置（兜底）
    "root": {
        "handlers": ["stdout"],
        "level": "WARNING",
    },
}

# 应用启动时初始化日志配置
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger("app")


# ─── 全局限流器（60 次/分钟，基于客户端 IP）──────────────────────────────────────
# 使用 slowapi，key_func 为客户端真实 IP；登录端点有额外的 5 次/分钟限制
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
)


# ─── 应用生命周期管理 ──────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用启动和关闭时的生命周期钩子。"""
    # 启动阶段
    logger.info(
        "GEO SaaS 后端启动",
        extra={
            "env": settings.APP_ENV,
            "debug": settings.DEBUG,
            "log_level": settings.LOG_LEVEL,
        },
    )
    # 注册事件处理器
    from app.events_registry import register_all_handlers  # noqa: PLC0415
    register_all_handlers()
    yield
    # 关闭阶段
    logger.info("GEO SaaS 后端关闭")


# ─── FastAPI 应用实例 ──────────────────────────────────────────────────────────

app = FastAPI(
    title="GEO SaaS API",
    description="面向中国 AI 搜索引擎的 SEO 优化工具 — 后端 API",
    version="0.1.0",
    # 生产环境关闭文档（安全考量）
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
    openapi_url="/openapi.json" if settings.is_development else None,
    lifespan=lifespan,
)

# ─── slowapi 限流中间件 ────────────────────────────────────────────────────────
# 挂载到 app.state.limiter，异常处理器捕获 RateLimitExceeded → 返回 429
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ─── 认证路由 ──────────────────────────────────────────────────────────────────
# 在应用实例化后注册路由，避免在 lifespan 中重复注册
from app.auth.routes import router as auth_router  # noqa: E402
from app.modules.admin.routes import router as admin_router  # noqa: E402
from app.modules.collector.routes import router as collector_router  # noqa: E402
from app.modules.content.routes import router as content_router  # noqa: E402
from app.modules.keywords.routes import router as keywords_router  # noqa: E402
from app.modules.reports.routes import router as reports_router  # noqa: E402
from app.modules.scoring.routes import router as scoring_router  # noqa: E402
from app.modules.sources.routes import router as sources_router  # noqa: E402

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(collector_router)
app.include_router(content_router)
app.include_router(keywords_router)
app.include_router(reports_router)
app.include_router(scoring_router)
app.include_router(sources_router)

# ─── CORS 中间件 ───────────────────────────────────────────────────────────────
# 允许的跨域来源从环境变量 ALLOWED_ORIGINS 读取，避免硬编码

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    # 明确列出允许的 HTTP 方法，避免 allow_methods=["*"] 过宽
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    # 明确列出允许的请求头，避免 allow_headers=["*"] 过宽
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


# ─── 请求耗时中间件 ────────────────────────────────────────────────────────────

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """为每个响应添加 X-Process-Time 头，便于性能监控。"""
    start_time = time.monotonic()
    response = await call_next(request)
    process_time = time.monotonic() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}"
    return response


# ─── 健康检查端点 ──────────────────────────────────────────────────────────────

@app.get(
    "/health",
    tags=["监控"],
    summary="服务健康检查",
    description="返回服务状态，供 Docker healthcheck 和负载均衡器使用。",
)
async def health_check() -> JSONResponse:
    """
    健康检查端点。

    返回：
    - status: "ok" 表示服务正常
    - version: 当前 API 版本
    - env: 当前运行环境
    """
    return JSONResponse(
        content={
            "status": "ok",
            "version": "0.1.0",
            "env": settings.APP_ENV,
        }
    )


# ─── 管理员健康检查端点 ─────────────────────────────────────────────────────────

@app.get(
    "/admin/health",
    tags=["管理"],
    summary="系统详细健康检查（admin only）",
    dependencies=[Depends(require_admin)],
)
async def admin_health(
    _user: TokenPayload = Depends(require_admin),
) -> JSONResponse:
    """
    管理员专用健康检查端点。
    返回 Celery worker/beat 状态、Redis 连接、DB 连接情况。
    """
    import redis.asyncio as aioredis  # noqa: PLC0415

    from app.database import engine  # noqa: PLC0415

    status: dict[str, str] = {
        "celery": "unknown",
        "redis": "unknown",
        "database": "unknown",
    }

    # 检查 Redis
    try:
        r = aioredis.Redis.from_url(settings.REDIS_URL)
        await r.ping()
        await r.aclose()
        status["redis"] = "ok"
    except Exception as e:
        status["redis"] = f"error: {e}"

    # 检查 DB
    try:
        async with engine.connect() as conn:
            await conn.execute(sa_text("SELECT 1"))
        status["database"] = "ok"
    except Exception as e:
        status["database"] = f"error: {e}"

    # 检查 Celery（尝试 inspect ping，超时则标记为 unknown）
    try:
        from celery_app import app as celery_app  # noqa: PLC0415
        inspector = celery_app.control.inspect(timeout=2.0)
        ping_result = inspector.ping()
        status["celery"] = "ok" if ping_result else "no_workers"
    except Exception as e:
        status["celery"] = f"error: {e}"

    return JSONResponse(content=status)
