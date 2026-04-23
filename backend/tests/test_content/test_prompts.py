"""
Prompt 模板测试

验证 render_prompt 对所有支持模板的渲染不崩溃，
且结果包含上下文数据。
"""
from __future__ import annotations

import pytest

from app.modules.content.prompts import PROMPT_TEMPLATES, render_prompt


# 默认测试上下文
DEFAULT_CONTEXT = {
    "brand_name": "老北京烤鸭店",
    "category": "餐饮",
    "location": "北京朝阳区",
    "diagnosis_hint": "缺少差异化描述",
    "keywords": "烤鸭 北京特色",
}


@pytest.mark.parametrize("template_key", list(PROMPT_TEMPLATES.keys()))
def test_render_prompt_all_templates(template_key: str):
    """所有模板均可渲染，返回非空字符串。"""
    platform, content_type = template_key.split("_", 1)
    system_prompt, user_prompt = render_prompt(platform, content_type, DEFAULT_CONTEXT)

    assert isinstance(system_prompt, str)
    assert isinstance(user_prompt, str)
    assert len(system_prompt) > 0
    assert len(user_prompt) > 0


def test_render_prompt_context_substitution():
    """上下文占位符替换正确，品牌名出现在 user prompt 中。"""
    system_prompt, user_prompt = render_prompt(
        "dianping",
        "title",
        DEFAULT_CONTEXT,
    )
    assert "老北京烤鸭店" in user_prompt
    assert "朝阳区" in user_prompt
    assert "缺少差异化描述" in user_prompt


def test_render_prompt_missing_keys_use_defaults():
    """缺失上下文 key 时使用默认值，不抛 KeyError。"""
    # 空上下文，所有 key 都缺失
    system_prompt, user_prompt = render_prompt("amap", "description", {})
    # 不崩溃即可，diagnosis_hint 应使用默认值
    assert "暂无诊断建议" in user_prompt


def test_render_prompt_unsupported_template_raises_key_error():
    """不支持的 platform/content_type 组合抛 KeyError。"""
    with pytest.raises(KeyError, match="不支持的 Prompt 模板"):
        render_prompt("unsupported_platform", "title", DEFAULT_CONTEXT)


def test_render_prompt_returns_tuple():
    """返回值为二元组 (system, user)。"""
    result = render_prompt("dianping", "long_post", DEFAULT_CONTEXT)
    assert isinstance(result, tuple)
    assert len(result) == 2


def test_all_six_templates_exist():
    """至少 6 个模板存在（dianping/amap x title/description/long_post）。"""
    required_keys = [
        "dianping_title",
        "dianping_description",
        "dianping_long_post",
        "amap_title",
        "amap_description",
        "amap_long_post",
    ]
    for key in required_keys:
        assert key in PROMPT_TEMPLATES, f"缺失模板：{key}"
