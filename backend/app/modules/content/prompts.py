"""
AI 内容生成 Prompt 模板

包含针对大众点评和高德地图的中文内容生成模板，
以及 helper 函数 render_prompt 负责渲染 (system, user) 元组。
"""
from __future__ import annotations

# ─── Prompt 模板字典 ───────────────────────────────────────────────────────────
# 键格式："{平台}_{内容类型}"
# 值为 (system_template, user_template) 元组
# 占位符：{brand_name} {category} {location} {diagnosis_hint} {keywords}

PROMPT_TEMPLATES: dict[str, tuple[str, str]] = {

    # ── 大众点评 ──────────────────────────────────────────────────────────────

    "dianping_title": (
        "你是一名专业的本地生活内容策划师，擅长为大众点评商家撰写吸引用户点击的标题。"
        "要求：简洁有力，10-20字，突出差异化卖点，不使用极限词。",
        "请为以下商家生成一条大众点评标题：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回标题文本，不加任何前缀或解释。",
    ),

    "dianping_description": (
        "你是一名专业的本地生活内容策划师，擅长为大众点评商家撰写吸引用户的商家简介。"
        "要求：语言亲切自然，80-150字，突出核心优势和服务特色，融入目标关键词但不堆砌。",
        "请为以下商家生成一条大众点评商家简介：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回简介文本，不加任何前缀或解释。",
    ),

    "dianping_long_post": (
        "你是一名专业的本地生活内容策划师，擅长为大众点评商家撰写深度种草长文。"
        "要求：内容真实、有场景感，300-500字，适当使用分段和小标题，融入目标关键词。",
        "请为以下商家生成一篇大众点评深度种草长文：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回长文内容，不加任何前缀或解释。",
    ),

    # ── 高德地图 ──────────────────────────────────────────────────────────────

    "amap_title": (
        "你是一名专业的本地生活内容策划师，擅长为高德地图商家撰写精准、高搜索转化率的标题。"
        "要求：简洁准确，10-20字，包含地理位置信息或行业关键词，避免极限表述。",
        "请为以下商家生成一条高德地图标题：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回标题文本，不加任何前缀或解释。",
    ),

    "amap_description": (
        "你是一名专业的本地生活内容策划师，擅长为高德地图商家撰写实用、清晰的商家介绍。"
        "要求：语言简练，80-150字，突出位置便利性、服务范围和核心优势，自然融入关键词。",
        "请为以下商家生成一条高德地图商家介绍：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回介绍文本，不加任何前缀或解释。",
    ),

    "amap_long_post": (
        "你是一名专业的本地生活内容策划师，擅长为高德地图商家撰写详细的服务说明长文。"
        "要求：内容结构清晰，300-500字，涵盖交通指引、服务项目、营业时间等实用信息，融入关键词。",
        "请为以下商家生成一篇高德地图服务说明长文：\n"
        "品牌名称：{brand_name}\n"
        "行业分类：{category}\n"
        "所在地区：{location}\n"
        "优化方向：{diagnosis_hint}\n"
        "目标关键词：{keywords}\n"
        "直接返回长文内容，不加任何前缀或解释。",
    ),
}


def render_prompt(
    platform: str,
    content_type: str,
    context: dict[str, str],
) -> tuple[str, str]:
    """
    渲染 Prompt 模板，返回 (system, user) 元组。

    参数：
    - platform: 目标平台，如 "dianping" / "amap"
    - content_type: 内容类型，如 "title" / "description" / "long_post"
    - context: 占位符映射字典，需包含 brand_name/category/location/diagnosis_hint/keywords

    返回：
    - (system_prompt, user_prompt) 元组

    抛出：
    - KeyError: 不支持的 platform/content_type 组合
    """
    template_key = f"{platform}_{content_type}"
    if template_key not in PROMPT_TEMPLATES:
        raise KeyError(
            f"不支持的 Prompt 模板：{template_key!r}，"
            f"可用模板：{list(PROMPT_TEMPLATES.keys())}"
        )

    # 提供默认值，防止缺失 key 导致 KeyError
    ctx = {
        "brand_name": context.get("brand_name", ""),
        "category": context.get("category", ""),
        "location": context.get("location", ""),
        "diagnosis_hint": context.get("diagnosis_hint", "暂无诊断建议"),
        "keywords": context.get("keywords", ""),
    }

    system_tpl, user_tpl = PROMPT_TEMPLATES[template_key]
    return system_tpl.format(**ctx), user_tpl.format(**ctx)
