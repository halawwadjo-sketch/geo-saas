"""降级管理器单元测试"""
from __future__ import annotations

import pytest

from app.modules.collector.degradation import DegradationLevel, DegradationManager


def test_initial_state_normal():
    mgr = DegradationManager()
    assert mgr.get_current_level("doubao") == DegradationLevel.NORMAL


def test_escalate_one_level():
    mgr = DegradationManager()
    level = mgr.escalate("doubao", "test")
    assert level == DegradationLevel.REDUCED_FREQUENCY


def test_three_failures_auto_escalate():
    mgr = DegradationManager()
    for _ in range(3):
        mgr.record_failure("doubao", "error")
    assert mgr.get_current_level("doubao") == DegradationLevel.REDUCED_FREQUENCY


def test_level4_should_skip():
    mgr = DegradationManager()
    mgr._states["doubao"] = mgr._create_state("doubao")
    for _ in range(4):
        mgr.escalate("doubao", "test")
    assert mgr.should_skip_collection("doubao") is True


def test_five_successes_auto_deescalate():
    mgr = DegradationManager()
    mgr.escalate("doubao", "test")  # 升到 Level 1
    for _ in range(5):
        mgr.record_success("doubao")
    assert mgr.get_current_level("doubao") == DegradationLevel.NORMAL


def test_frequency_multiplier_level1():
    mgr = DegradationManager()
    mgr.escalate("doubao", "test")
    assert mgr.get_frequency_multiplier("doubao") == 0.5


def test_frequency_multiplier_normal():
    mgr = DegradationManager()
    assert mgr.get_frequency_multiplier("doubao") == 1.0
