"""
采集调度器 — 分散请求时间，避免集中触发反爬

设计：
- 采集窗口：06:00-23:00
- 同引擎相邻请求：≥5分钟间隔
- Playwright 全局并发：asyncio.Semaphore(4)
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

COLLECTION_WINDOW = (6, 23)       # 小时
MIN_INTERVAL_SECONDS = 300        # 5分钟
MAX_CONCURRENT_PLAYWRIGHT = 4

playwright_semaphore = asyncio.Semaphore(MAX_CONCURRENT_PLAYWRIGHT)


@dataclass
class CollectionSchedule:
    keyword: str
    engine: str
    scheduled_at: datetime
    priority: int = 0  # 越小优先级越高


def distribute_collection_times(
    keywords: list[str],
    engines: list[str],
    base_date: date | None = None,
) -> list[CollectionSchedule]:
    """
    将关键词×引擎组合均匀分散到采集窗口内，按 priority 排序。

    窗口开始时间 + 每个任务按索引均匀分配时间槽。
    priority = keyword 的索引（越小越优先）。
    """
    if base_date is None:
        base_date = datetime.now(tz=timezone.utc).date()

    window_start_hour, window_end_hour = COLLECTION_WINDOW
    window_seconds = (window_end_hour - window_start_hour) * 3600

    total_tasks = len(keywords) * len(engines)
    if total_tasks == 0:
        return []

    # 均匀分布间隔（秒）
    if total_tasks > 1:
        interval = window_seconds / total_tasks
    else:
        interval = 0

    # 窗口开始时间（UTC）
    window_start = datetime(
        base_date.year,
        base_date.month,
        base_date.day,
        window_start_hour,
        0,
        0,
        tzinfo=timezone.utc,
    )

    schedules: list[CollectionSchedule] = []
    idx = 0
    for kw_idx, keyword in enumerate(keywords):
        for engine in engines:
            offset_seconds = int(idx * interval)
            scheduled_at = window_start + timedelta(seconds=offset_seconds)
            schedules.append(
                CollectionSchedule(
                    keyword=keyword,
                    engine=engine,
                    scheduled_at=scheduled_at,
                    priority=kw_idx,
                )
            )
            idx += 1

    # 按 scheduled_at 排序
    schedules.sort(key=lambda s: s.scheduled_at)
    return schedules


def enforce_min_interval(
    schedules: list[CollectionSchedule],
) -> list[CollectionSchedule]:
    """
    确保同引擎相邻任务间隔≥5分钟（调整 scheduled_at）。

    按引擎分组，若相邻两个任务间隔 < MIN_INTERVAL_SECONDS，则将后者推迟。
    """
    # 按引擎分组处理
    engine_last_time: dict[str, datetime] = {}

    # 先按 scheduled_at 排序
    sorted_schedules = sorted(schedules, key=lambda s: s.scheduled_at)

    result: list[CollectionSchedule] = []
    for sched in sorted_schedules:
        engine = sched.engine
        min_interval = timedelta(seconds=MIN_INTERVAL_SECONDS)

        if engine in engine_last_time:
            last_time = engine_last_time[engine]
            earliest_allowed = last_time + min_interval
            if sched.scheduled_at < earliest_allowed:
                # 推迟到最早允许时间
                sched = CollectionSchedule(
                    keyword=sched.keyword,
                    engine=sched.engine,
                    scheduled_at=earliest_allowed,
                    priority=sched.priority,
                )

        engine_last_time[engine] = sched.scheduled_at
        result.append(sched)

    return result


def get_next_available_slot(
    engine: str,
    after: datetime | None = None,
) -> datetime:
    """
    计算下一个在采集窗口内的可用时间槽。

    规则：
    - 若 after 在窗口外，返回当天（或次日）窗口开始时间
    - 若 after 已在窗口内，返回 after + MIN_INTERVAL_SECONDS
    - 跨越到窗口结束后，推到次日窗口开始
    """
    window_start_hour, window_end_hour = COLLECTION_WINDOW

    if after is None:
        after = datetime.now(tz=timezone.utc)

    # 确保 after 有时区
    if after.tzinfo is None:
        after = after.replace(tzinfo=timezone.utc)

    def _window_start_for_date(d: date) -> datetime:
        return datetime(
            d.year, d.month, d.day,
            window_start_hour, 0, 0,
            tzinfo=timezone.utc,
        )

    def _window_end_for_date(d: date) -> datetime:
        return datetime(
            d.year, d.month, d.day,
            window_end_hour, 0, 0,
            tzinfo=timezone.utc,
        )

    current_date = after.date()
    window_start = _window_start_for_date(current_date)
    window_end = _window_end_for_date(current_date)

    # after 在窗口开始前
    if after < window_start:
        return window_start

    # after 在窗口内
    if after < window_end:
        candidate = after + timedelta(seconds=MIN_INTERVAL_SECONDS)
        # 候选时间仍在窗口内
        if candidate < window_end:
            return candidate
        # 候选时间超出窗口，推到次日
        next_date = current_date + timedelta(days=1)
        return _window_start_for_date(next_date)

    # after 在窗口结束后，推到次日窗口开始
    next_date = current_date + timedelta(days=1)
    return _window_start_for_date(next_date)
