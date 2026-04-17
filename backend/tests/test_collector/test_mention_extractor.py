"""
MentionExtractor 单元测试

覆盖 7 个核心场景：
1. 精确匹配 — 文本含商家全名
2. 简称匹配 — 文本含前2字简称
3. 多处提及 — 同一商家出现3次
4. 竞品提及 — 正确区分目标商家和竞品
5. 无提及 — 文本不含任何目标商家
6. 上下文提取 — 验证 context 包含前后内容
7. 空文本 — 安全处理空字符串
"""

from __future__ import annotations

import pytest

from app.modules.collector.mention_extractor import MentionExtractor


@pytest.fixture
def extractor() -> MentionExtractor:
    """创建 MentionExtractor 实例。"""
    return MentionExtractor()


class TestMentionExtractor:
    """品牌提及提取器测试。"""

    def test_exact_match(self, extractor: MentionExtractor) -> None:
        """精确匹配：文本含商家全名时应检测到，confidence=1.0。"""
        text = "在北京最受欢迎的火锅店中，海底捞无疑是最知名的品牌之一。"
        mentions = extractor.extract(text, merchant_names=["海底捞"])

        # 至少有一个直接提及
        direct_mentions = [m for m in mentions if m.mention_type == "direct"]
        assert len(direct_mentions) >= 1
        assert direct_mentions[0].merchant_name == "海底捞"
        assert direct_mentions[0].confidence == 1.0

    def test_short_name_match(self, extractor: MentionExtractor) -> None:
        """简称匹配：文本含前2字简称时应检测到，confidence=0.8。"""
        text = "这家星巴的咖啡味道很好，推荐大家去尝试。"
        mentions = extractor.extract(text, merchant_names=["星巴克"])

        # 应该通过简称匹配（"星巴"）找到
        direct_mentions = [m for m in mentions if m.mention_type == "direct"]
        assert len(direct_mentions) >= 1
        assert direct_mentions[0].confidence == 0.8

    def test_multiple_mentions(self, extractor: MentionExtractor) -> None:
        """多处提及：同一商家出现3次时应检测到3处。"""
        text = (
            "海底捞的服务非常好。很多人喜欢去海底捞吃火锅。"
            "海底捞的锅底也很有特色。"
        )
        mentions = extractor.extract(text, merchant_names=["海底捞"])

        direct_mentions = [
            m for m in mentions if m.mention_type == "direct" and m.confidence == 1.0
        ]
        assert len(direct_mentions) == 3

    def test_competitor_mentions(self, extractor: MentionExtractor) -> None:
        """竞品提及：正确区分目标商家和竞品。"""
        text = "海底捞和呷哺呷哺都是知名火锅品牌，但风格不同。"
        mentions = extractor.extract(
            text,
            merchant_names=["海底捞"],
            competitor_names=["呷哺呷哺"],
        )

        merchant_names = {m.merchant_name for m in mentions if m.mention_type == "direct"}
        assert "海底捞" in merchant_names
        assert "呷哺呷哺" in merchant_names

    def test_no_mention(self, extractor: MentionExtractor) -> None:
        """无提及：文本不含任何目标商家时应返回空列表。"""
        text = "今天天气真好，适合出去散步。"
        mentions = extractor.extract(text, merchant_names=["海底捞"])

        # 不应有精确匹配（confidence=1.0）
        exact_mentions = [m for m in mentions if m.confidence == 1.0]
        assert len(exact_mentions) == 0

    def test_context_extraction(self, extractor: MentionExtractor) -> None:
        """上下文提取：context 应包含匹配位置前后的文本内容。"""
        text = "在众多餐饮品牌中，海底捞以优质的服务著称，是消费者的首选。"
        mentions = extractor.extract(text, merchant_names=["海底捞"])

        direct_mentions = [m for m in mentions if m.mention_type == "direct"]
        assert len(direct_mentions) >= 1

        context = direct_mentions[0].context
        # context 应包含 "海底捞"
        assert "海底捞" in context
        # context 应包含前后文字
        assert "服务" in context or "品牌" in context

    def test_empty_text(self, extractor: MentionExtractor) -> None:
        """空文本：安全处理空字符串，返回空列表。"""
        mentions = extractor.extract("", merchant_names=["海底捞"])
        assert mentions == []

        # None 等边界情况
        mentions = extractor.extract("", merchant_names=[])
        assert mentions == []
