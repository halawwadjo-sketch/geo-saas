"""
Celery 应用实例 — GEO SaaS 异步任务队列

配置：
- broker/backend: Redis（从环境变量读取）
- Beat schedule: 3 个定时任务
- autodiscover: 动态扫描 app.modules 下所有 tasks.py
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import settings

app = Celery(
    "geo_saas",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

app.conf.update(
    # 序列化
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # 时区
    timezone="Asia/Shanghai",
    enable_utc=True,
    # 结果过期时间（24 小时）
    result_expires=86400,
    # 任务执行超时（10 分钟）
    task_soft_time_limit=600,
    task_time_limit=660,
    # Worker 并发数（gevent pool 下并发数从命令行 -c 参数传入）
    worker_prefetch_multiplier=1,
    # 任务 acks_late：任务执行完毕后才确认，防止任务丢失
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Beat 定时任务
    beat_schedule={
        # 每日凌晨 2:00 触发全量采集
        "daily-collection": {
            "task": "app.modules.collector.tasks.collect_all_clients",
            "schedule": crontab(hour=2, minute=0),
            "options": {"queue": "collection"},
        },
        # 每周一 4:00 更新逆向工程模型
        "weekly-reverse-model": {
            "task": "app.modules.collector.tasks.update_reverse_models",
            "schedule": crontab(hour=4, minute=0, day_of_week=1),
            "options": {"queue": "analysis"},
        },
        # 每周一 6:00 生成周报快照
        "weekly-snapshot": {
            "task": "app.modules.collector.tasks.generate_weekly_snapshots",
            "schedule": crontab(hour=6, minute=0, day_of_week=1),
            "options": {"queue": "report"},
        },
    },
)

# 动态 autodiscover — 扫描 app.modules 下所有 tasks.py
# Step 7/8 创建 tasks.py 后自动被发现，无需修改此文件
app.autodiscover_tasks(packages=["app.modules"])
