"""
Celery 应用实例 — 占位配置
完整的 Beat schedule、autodiscover、事件处理在 Step 4 中实现
"""
import os

from celery import Celery

# 从环境变量读取 broker URL，回退到本地默认值
broker_url = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

app = Celery(
    "geo_saas",
    broker=broker_url,
    backend=result_backend,
)

# 基础配置
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
)
