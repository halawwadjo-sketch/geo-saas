"""
Demo 种子数据脚本 — 为演示环境生成一份完整的样例数据

创建内容：
- 1 个管理员账户（admin / admin123）
- 1 个查看者账户（viewer / viewer123）
- 1 个 Merchant（商家）
- 1 个 Client（客户）
- 5 个 Keyword（覆盖 T1/T2/T3 三个意图层级）
- 20 条 CollectionResult（模拟 7 天采集结果）
- 2 条 ReportSnapshot（本周 + 上周）

用法：
    cd backend
    python -m scripts.seed_demo

    或在 docker 中：
    docker-compose exec backend python -m scripts.seed_demo
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta

import bcrypt
from sqlalchemy import select

from app.database import get_service_session
from app.models import (
    Client,
    ClientMode,
    CollectionResult,
    IntentTier,
    Keyword,
    KeywordStatus,
    Merchant,
    OnboardingStatus,
    ReportSnapshot,
    User,
    UserRole,
)

def _hash(pw: str) -> str:
    """直接用 bcrypt（避开 passlib 与 bcrypt 5.x 的兼容性问题）。"""
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

# ─── 样例数据常量 ───────────────────────────────────────────────────────────────

DEMO_MERCHANT = {
    "name": "示例咖啡 · 外滩旗舰店",
    "category": "餐饮-咖啡",
    "city": "上海",
    "district": "黄浦区",
    "address": "上海市黄浦区中山东一路 18 号外滩源",
    "phone": "021-6323-xxxx",
    "extra_info": {
        "营业时间": "07:00-22:00",
        "人均消费": "80 元",
        "特色": "外滩景观位 / 手冲咖啡 / 烘焙工坊",
    },
}

DEMO_KEYWORDS = [
    ("外滩咖啡馆推荐", IntentTier.T1),
    ("上海黄浦区特色咖啡", IntentTier.T1),
    ("外滩附近适合下午茶的地方", IntentTier.T2),
    ("上海手冲咖啡哪家好", IntentTier.T2),
    ("咖啡馆", IntentTier.T3),
]

SAMPLE_RAW_TEXTS = [
    "在上海外滩附近，推荐几家不错的咖啡馆：示例咖啡外滩旗舰店主打手冲精品豆，环境非常安静。",
    "上海黄浦区的特色咖啡店有不少，示例咖啡的烘焙工坊体验课值得一试。",
    "外滩一带适合下午茶的地方包括：示例咖啡、某 X 咖啡、某 Y 茶室等。",
    "上海手冲咖啡做得不错的有示例咖啡（外滩源）、Seesaw 精选店等。",
    "常见的连锁咖啡品牌大家都熟悉，但独立咖啡店如示例咖啡更有特色。",
]


async def seed() -> None:
    async with get_service_session() as session:
        # ─── 用户 ───────────────────────────────────────────────────────────────
        existing = await session.execute(select(User).where(User.username == "admin"))
        if existing.scalar_one_or_none() is not None:
            print("种子数据已存在（用户 admin 已创建），跳过。")
            print("如需重置，请手动清空数据库：docker-compose down -v && docker-compose up -d")
            return

        admin = User(
            username="admin",
            hashed_password=_hash("admin123"),
            role=UserRole.admin,
            client_ids=[],
        )
        viewer = User(
            username="viewer",
            hashed_password=_hash("viewer123"),
            role=UserRole.viewer,
            client_ids=[],
        )
        session.add_all([admin, viewer])
        await session.flush()

        # ─── 商家 + 客户 ────────────────────────────────────────────────────────
        merchant = Merchant(**DEMO_MERCHANT)
        session.add(merchant)
        await session.flush()

        client = Client(
            merchant_id=merchant.id,
            mode=ClientMode.attack,
            config={"target_engines": ["doubao", "tongyi"], "demo": True},
            onboarding_status=OnboardingStatus.completed,
        )
        session.add(client)
        await session.flush()

        # 把该 client 授权给 admin 和 viewer
        admin.client_ids = [str(client.id)]
        viewer.client_ids = [str(client.id)]

        # ─── 关键词 ────────────────────────────────────────────────────────────
        keywords = [
            Keyword(
                client_id=client.id,
                keyword=text,
                intent_tier=tier,
                status=KeywordStatus.active,
                seasonal_tags=[],
            )
            for text, tier in DEMO_KEYWORDS
        ]
        session.add_all(keywords)
        await session.flush()

        # ─── 采集结果（过去 7 天 × ~3 条/关键词 = 约 20 条）────────────────────
        now = datetime.utcnow()
        engines = ["doubao", "tongyi"]
        count = 0
        for kw in keywords:
            for day_offset in range(4):  # 近 4 天
                if count >= 20:
                    break
                ts = now - timedelta(days=day_offset, hours=random.randint(0, 23))
                raw = random.choice(SAMPLE_RAW_TEXTS)
                mentions = ["示例咖啡"] if "示例咖啡" in raw else []
                cr = CollectionResult(
                    client_id=client.id,
                    keyword_id=kw.id,
                    engine=random.choice(engines),
                    raw_text=raw,
                    mentions=mentions,
                    cited_sources=[],
                    dom_fingerprint=f"demo-{kw.id}-{day_offset}",
                    quality_check_passed=True,
                    location={"city": "上海", "ip_region": "上海-黄浦"},
                )
                # 手动设置 created_at 以模拟历史
                cr.created_at = ts
                session.add(cr)
                count += 1

        # ─── 报告快照（上周 + 本周）────────────────────────────────────────────
        this_week = ReportSnapshot(
            client_id=client.id,
            label=f"周报 {now.strftime('%Y-W%W')}",
            snapshot_data={
                "period": "本周",
                "visibility_score": 72,
                "mention_rate": 0.58,
                "competitor_gap": 12,
                "top_keywords": [kw.keyword for kw in keywords[:3]],
            },
        )
        last_week_ts = now - timedelta(days=7)
        last_week = ReportSnapshot(
            client_id=client.id,
            label=f"周报 {last_week_ts.strftime('%Y-W%W')}",
            snapshot_data={
                "period": "上周",
                "visibility_score": 65,
                "mention_rate": 0.49,
                "competitor_gap": 18,
                "top_keywords": [kw.keyword for kw in keywords[:3]],
            },
        )
        last_week.created_at = last_week_ts
        session.add_all([this_week, last_week])

        await session.commit()

        print("✅ Demo 种子数据已写入：")
        print(f"   管理员账户  : admin / admin123")
        print(f"   查看者账户  : viewer / viewer123")
        print(f"   Merchant ID : {merchant.id}")
        print(f"   Client ID   : {client.id}")
        print(f"   关键词      : {len(keywords)} 条")
        print(f"   采集结果    : {count} 条")
        print(f"   报告快照    : 2 条")


if __name__ == "__main__":
    asyncio.run(seed())
