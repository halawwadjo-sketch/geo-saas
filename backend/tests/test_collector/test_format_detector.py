"""DOM 指纹变化检测单元测试"""
from __future__ import annotations

import pytest

from app.modules.collector.format_detector import FormatChangeDetector


def test_fingerprint_deterministic():
    detector = FormatChangeDetector()
    html = '<div class="answer main"><span class="text">Hello</span></div>'
    fp1 = detector.compute_fingerprint(html, "doubao")
    fp2 = detector.compute_fingerprint(html, "doubao")
    assert fp1 == fp2


def test_no_change_same_html():
    detector = FormatChangeDetector()
    html = '<div class="answer"><p class="content">Test</p></div>'
    detector.update_fingerprint(html, "doubao")
    assert detector.check_for_changes(html, "doubao") is False


def test_detects_completely_different_html():
    detector = FormatChangeDetector()
    html1 = '<div class="answer main content"><p class="text body">Old</p></div>'
    html2 = '<section class="result-box new-layout"><article class="post-item entry">New</article></section>'
    detector.update_fingerprint(html1, "doubao")
    assert detector.check_for_changes(html2, "doubao") is True


def test_first_time_no_change():
    detector = FormatChangeDetector()
    html = '<div class="test">content</div>'
    # 第一次检测，无历史记录，应返回 False 并存储
    result = detector.check_for_changes(html, "tongyi")
    assert result is False
