"""数据质量关卡单元测试"""
from __future__ import annotations

import pytest

from app.core.quality_gate import (
    SCORE_CHANGE_THRESHOLD,
    TASK_BURST_LIMIT,
    TASK_BURST_TRUNCATE,
    DataQualityGate,
)


def test_validate_collection_success():
    """采集结果完整时返回 True。"""
    gate = DataQualityGate()
    result = gate.validate_collection({
        "raw_text": "AI 搜索结果正文内容",
        "mentions": ["商家A", "商家B"],
        "engine": "doubao",
    })
    assert result is True


def test_validate_collection_empty_raw_text():
    """raw_text 为空时返回 False。"""
    gate = DataQualityGate()
    result = gate.validate_collection({
        "raw_text": "",
        "mentions": [],
        "engine": "doubao",
    })
    assert result is False


def test_validate_collection_missing_engine():
    """engine 字段缺失时返回 False。"""
    gate = DataQualityGate()
    result = gate.validate_collection({
        "raw_text": "内容",
        "mentions": [],
        "engine": "",
    })
    assert result is False


def test_validate_score_change_normal():
    """delta=10，未超阈值，返回 True。"""
    gate = DataQualityGate()
    assert gate.validate_score_change(60.0, 70.0) is True


def test_validate_score_change_large():
    """delta=20，超过15，返回 False。"""
    gate = DataQualityGate()
    assert gate.validate_score_change(60.0, 80.0) is False


def test_validate_task_generation_normal():
    """任务数未超限时原样返回。"""
    gate = DataQualityGate()
    tasks = [{"title": f"任务{i}"} for i in range(5)]
    result = gate.validate_task_generation(tasks)
    assert len(result) == 5


def test_validate_task_generation_burst():
    """任务数超过 TASK_BURST_LIMIT 时截断为 TASK_BURST_TRUNCATE。"""
    gate = DataQualityGate()
    tasks = [{"title": f"任务{i}"} for i in range(15)]
    result = gate.validate_task_generation(tasks)
    assert len(result) == TASK_BURST_TRUNCATE
