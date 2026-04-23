"""
AI 内容生成服务

核心功能：
- 根据客户 + 商家信息 + 诊断问题生成优化内容
- 调用 LLM 生成文本，执行 AI 痕迹检测和敏感词过滤
- 记录成本用量，发布 EVENT_CONTENT_GENERATED 事件
"""
from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cost_controller import cost_controller
from app.core.llm_client import LLMNotConfiguredError, llm_client
from app.events import EVENT_CONTENT_GENERATED, event_bus
from app.models.client import Client
from app.models.diagnostic_issue import DiagnosticIssue, IssueStatus
from app.models.generated_content import ContentStatus, GeneratedContent
from app.modules.content.prompts import render_prompt

logger = logging.getLogger("app.content.service")

# ─── 敏感词黑名单 ──────────────────────────────────────────────────────────────
SENSITIVE_WORDS: list[str] = ["最佳", "第一", "唯一", "最好", "国家级"]

# ─── AI 痕迹检测关键词 ─────────────────────────────────────────────────────────
AI_TRACE_KEYWORDS: list[str] = ["作为一个 AI", "我是 AI", "作为 AI 助手"]


def _detect_sensitive(text: str) -> dict:
    """
    检测文本中的敏感词。

    返回：
    - {"found": bool, "words": list[str]}
    """
    found_words = [word for word in SENSITIVE_WORDS if word in text]
    return {"found": bool(found_words), "words": found_words}


def _detect_ai_trace(text: str) -> dict:
    """
    检测文本中的 AI 痕迹关键词。

    返回：
    - {"found": bool, "keywords": list[str]}
    """
    found_keywords = [kw for kw in AI_TRACE_KEYWORDS if kw in text]
    return {"found": bool(found_keywords), "keywords": found_keywords}


class ContentGenerationService:
    """AI 内容生成服务，负责生成、检测和持久化内容。"""

    async def generate_content(
        self,
        client_id: UUID,
        platform: str,
        content_type: str,
        target_engine: str = "doubao",
        variant_count: int = 1,
        session: AsyncSession = None,
    ) -> list[GeneratedContent]:
        """
        为指定客户生成 AI 优化内容。

        步骤：
        1. 查询 client + merchant 信息
        2. 查询最近 3 条 open DiagnosticIssue 作为优化提示
        3. 检查每日成本限额
        4. 循环生成 variant_count 个变体：渲染 Prompt → LLM 调用 → 检测 → 写库
        5. 记录用量 + 发布事件

        参数：
        - client_id: 客户 UUID
        - platform: 目标平台（dianping / amap）
        - content_type: 内容类型（title / description / long_post）
        - target_engine: 目标 AI 搜索引擎（默认 doubao）
        - variant_count: 生成变体数量（默认 1）
        - session: 数据库 session

        返回：
        - 生成的 GeneratedContent 列表；成本超限时返回 []

        抛出：
        - LLMNotConfiguredError: LLM 未配置时抛出（不捕获，向上传播）
        """
        # 1. 查询 client + merchant
        client_result = await session.execute(
            select(Client).where(Client.id == client_id)
        )
        client = client_result.scalar_one_or_none()

        if client is None:
            logger.warning("generate_content: 客户不存在 client_id=%s", client_id)
            return []

        # 加载关联商家（lazy load 避免）
        await session.refresh(client, ["merchant"])
        merchant = client.merchant

        # 2. 查询最近 3 条 open 诊断问题作为优化提示
        issues_result = await session.execute(
            select(DiagnosticIssue)
            .where(
                DiagnosticIssue.client_id == client_id,
                DiagnosticIssue.status == IssueStatus.open,
            )
            .order_by(DiagnosticIssue.created_at.desc())
            .limit(3)
        )
        issues = issues_result.scalars().all()

        # 将诊断建议拼接为优化提示
        diagnosis_hint = "；".join(
            issue.fix_suggestion
            for issue in issues
            if issue.fix_suggestion
        ) or "暂无诊断建议"

        # 3. 检查成本限额
        allowed = await cost_controller.check_limit(
            client_id=client_id,
            cost_type="llm_generation",
            session=session,
        )
        if not allowed:
            logger.warning(
                "generate_content: 客户已达今日 LLM 生成限额 client_id=%s",
                client_id,
            )
            return []

        # 构建 prompt 渲染上下文
        location_parts = [
            part for part in [
                merchant.city if merchant else None,
                merchant.district if merchant else None,
            ]
            if part
        ]
        location = "".join(location_parts) or ""

        prompt_context = {
            "brand_name": merchant.name if merchant else "",
            "category": merchant.category or "",
            "location": location,
            "diagnosis_hint": diagnosis_hint,
            "keywords": "",  # 暂无关键词 config，留空
        }

        # 4. 循环生成变体
        generated_list: list[GeneratedContent] = []

        for i in range(variant_count):
            system_prompt, user_prompt = render_prompt(
                platform=platform,
                content_type=content_type,
                context=prompt_context,
            )

            # LLM 调用（LLMNotConfiguredError 向上传播，不捕获）
            content_text = await llm_client.chat(
                system=system_prompt,
                user=user_prompt,
                max_tokens=1500,
                temperature=0.8,
            )

            # 轻量检测
            ai_trace_result = _detect_ai_trace(content_text)
            sensitive_result = _detect_sensitive(content_text)

            # 质量检查摘要
            quality_check = {
                "ai_trace_found": ai_trace_result["found"],
                "sensitive_found": sensitive_result["found"],
                "char_count": len(content_text),
            }

            # 写入数据库
            record = GeneratedContent(
                client_id=client_id,
                platform=platform,
                content_type=content_type,
                target_engine=target_engine,
                content_text=content_text,
                variant_index=i,
                quality_check=quality_check,
                ai_trace_flags=ai_trace_result,
                sensitive_flags=sensitive_result,
                status=ContentStatus.draft,
            )
            session.add(record)
            await session.flush()
            await session.refresh(record)

            generated_list.append(record)
            logger.info(
                "generate_content: 变体 %d 生成完毕 client_id=%s platform=%s type=%s",
                i,
                client_id,
                platform,
                content_type,
            )

        if not generated_list:
            return []

        # 5. 记录用量
        await cost_controller.record_usage(
            client_id=client_id,
            cost_type="llm_generation",
            quantity=len(generated_list),
            session=session,
        )

        # 发布事件
        await event_bus.emit(
            EVENT_CONTENT_GENERATED,
            {
                "client_id": str(client_id),
                "platform": platform,
                "content_type": content_type,
                "count": len(generated_list),
                "content_ids": [str(r.id) for r in generated_list],
            },
            session=session,
        )

        return generated_list


# 全局单例
content_generation_service = ContentGenerationService()
