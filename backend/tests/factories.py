"""
测试数据工厂 — 使用 factory_boy 生成测试用 ORM 模型实例

工厂列表：
- MerchantFactory: 生成 Merchant 测试数据
- ClientFactory: 生成 Client 测试数据
- UserFactory: 生成 User 测试数据（默认密码 test_password_123）
"""

from __future__ import annotations

import factory
from passlib.context import CryptContext

from app.models.client import Client
from app.models.keyword import Keyword
from app.models.merchant import Merchant
from app.models.user import User

# 密码哈希上下文，与生产代码保持一致（bcrypt scheme）
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 测试用默认明文密码（固定值，便于测试断言）
TEST_PASSWORD = "test_password_123"


class MerchantFactory(factory.Factory):
    """商家数据工厂。"""

    class Meta:
        model = Merchant

    # 使用 zh_CN locale 生成中文公司名
    name = factory.Faker("company", locale="zh_CN")
    category = factory.Faker("word", locale="zh_CN")


class ClientFactory(factory.Factory):
    """客户数据工厂。"""

    class Meta:
        model = Client

    # merchant_id 需要由测试自行提供（依赖 Merchant 的 id）
    merchant_id = factory.LazyFunction(lambda: None)
    mode = "maintain"
    onboarding_status = "pending"


class UserFactory(factory.Factory):
    """用户数据工厂。

    默认密码为 TEST_PASSWORD（test_password_123），已经过 bcrypt 哈希。
    sequence 确保每个测试生成唯一的用户名。
    """

    class Meta:
        model = User

    # sequence 保证用户名唯一，避免并发测试冲突
    username = factory.Sequence(lambda n: f"user_{n}")
    # 默认密码 hash，测试可直接使用 TEST_PASSWORD 验证
    hashed_password = factory.LazyFunction(
        lambda: _pwd_context.hash(TEST_PASSWORD)
    )
    # 默认角色为查看者
    role = "viewer"
    # 默认无授权 client
    client_ids = factory.LazyFunction(list)
