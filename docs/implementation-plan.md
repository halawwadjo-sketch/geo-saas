# GEO SaaS 详细实施计划

> 基于设计规格文档 v1.1 生成
> 日期: 2026-04-12
> 状态: 待审查

---

## 目录

1. [总体架构与依赖关系](#1-总体架构与依赖关系)
2. [Phase 1: 基础+采集层 (第1-3周)](#2-phase-1-基础采集层)
3. [Phase 2: 分析层 (第4-6周)](#3-phase-2-分析层)
4. [Phase 3: 执行+交付层 (第7-9周)](#4-phase-3-执行交付层)
5. [Phase 4: 全局优化 (第10-12周)](#5-phase-4-全局优化)
6. [风险点与技术决策](#6-风险点与技术决策)
7. [测试策略](#7-测试策略)

---

## 1. 总体架构与依赖关系

### 1.1 构建顺序

```
第1轮: ⓪ 基础设施层（认证、数据库、事件总线、任务队列）
第2轮: ① 采集器 + ② 信源分析（并行，无上游依赖）
第3轮: ③ 逆向分析（依赖①②的数据）
第4轮: ④ 评分 + ⑤ 竞对（并行，依赖①②③）
第5轮: ⑥ 任务引擎 + ⑦ 内容生成 + ⑧ 报告门户（依赖④⑤）
```

### 1.2 项目根目录结构

```
geo-saas/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI 入口
│   │   ├── config.py                # Pydantic Settings 配置
│   │   ├── database.py              # AsyncSession 工厂
│   │   ├── events.py                # 事件总线
│   │   ├── deps.py                  # FastAPI 依赖注入
│   │   ├── auth/
│   │   │   ├── __init__.py
│   │   │   ├── jwt.py               # JWT 编解码
│   │   │   ├── routes.py            # 登录/刷新接口
│   │   │   └── middleware.py        # 认证中间件
│   │   ├── models/                  # SQLAlchemy 模型
│   │   ├── schemas/                 # Pydantic 模型
│   │   ├── modules/
│   │   │   ├── collector/           # ① AI搜索采集器
│   │   │   ├── source_analyzer/     # ② 信源分析
│   │   │   ├── reverse_engine/      # ③ 逆向分析
│   │   │   ├── scoring/             # ④ 评分引擎
│   │   │   ├── competitor/          # ⑤ 竞对分析
│   │   │   ├── task_engine/         # ⑥ 任务引擎
│   │   │   ├── content_gen/         # ⑦ 内容生成
│   │   │   └── report/              # ⑧ 报告门户
│   │   ├── core/                    # 跨模块共享服务
│   │   │   ├── llm_client.py        # OpenAI 兼容 LLM 客户端
│   │   │   ├── cost_controller.py   # 成本控制
│   │   │   ├── quality_gate.py      # 数据质量关卡
│   │   │   └── knowledge_graph.py   # 知识图谱读写（merchants.extra_info）
│   │   └── utils/                   # 工具函数
│   ├── alembic/                     # 数据库迁移
│   │   ├── alembic.ini
│   │   ├── env.py
│   │   └── versions/
│   ├── celery_app.py                # Celery 配置
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/
│       ├── conftest.py
│       ├── test_auth/
│       ├── test_collector/
│       └── ...
├── frontend/
│   ├── src/
│   │   ├── app/                     # Next.js App Router
│   │   ├── components/              # 通用组件
│   │   ├── modules/                 # 模块页面
│   │   └── lib/                     # API 客户端等
│   ├── package.json
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
├── CLAUDE.md
└── docs/
    └── implementation-plan.md
```

---

## 2. Phase 1: 基础+采集层 (第1-3周)

### 2.1 第1周: ⓪ 基础设施层

#### Day 1-2: 项目脚手架 + Docker + 数据库

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `docker-compose.yml` | PostgreSQL 16 + Redis 7 + backend + celery_worker + celery_beat + frontend |
| `.env.example` | 所有环境变量模板 |
| `backend/Dockerfile` | Python 3.12 + Playwright 依赖 |
| `backend/requirements.txt` | 全部 Python 依赖 |
| `backend/app/main.py` | FastAPI 应用入口，挂载路由、中间件、事件处理器 |
| `backend/app/config.py` | `class Settings(BaseSettings)` 配置管理 |
| `backend/app/database.py` | AsyncEngine + AsyncSession 工厂 |
| `backend/alembic/env.py` | Alembic 异步迁移配置 |
| `backend/alembic/versions/001_initial_schema.py` | 全部核心表的初始迁移 |

**`backend/requirements.txt` 关键依赖:**

```
fastapi==0.115.*
uvicorn[standard]==0.34.*
sqlalchemy[asyncio]==2.0.*
asyncpg==0.30.*
alembic==1.14.*
pydantic==2.10.*
pydantic-settings==2.7.*
celery[redis]==5.4.*
redis==5.2.*
playwright==1.49.*
openai==1.60.*
python-jose[cryptography]==3.3.*
passlib[bcrypt]==1.7.*
httpx==0.28.*
```

**`backend/app/config.py` 关键类:**

```python
class Settings(BaseSettings):
    # 数据库
    DATABASE_URL: str
    # Redis
    REDIS_URL: str
    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    # LLM
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    # 成本控制
    LLM_DAILY_LIMIT_PER_CLIENT: int = 50
    SCRAPE_DAILY_LIMIT_PER_CLIENT: int = 200

    model_config = SettingsConfigDict(env_file=".env")
```

**`backend/app/database.py` 关键函数:**

```python
async def get_async_engine() -> AsyncEngine
async def get_session() -> AsyncGenerator[AsyncSession, None]  # FastAPI Depends
class Base(DeclarativeBase): pass  # 所有模型继承
```

**初始迁移 `001_initial_schema.py` 包含的表 (20张):**

1. `merchants` — 商户核心实体
2. `merchant_relations` — 商户关系（竞对/品类/区域关联）
3. `clients` — 客户绑定商户+服务配置
4. `users` — 服务商/客户用户
5. `keywords` — 查询词库
6. `collection_results` — AI搜索采集结果
7. `source_records` — 信源数据
8. `reverse_models` — 逆向分析模型
9. `score_history` — 评分历史
10. `diagnostic_issues` — 诊断问题
11. `competitors` — 竞对
12. `optimization_tasks` — 优化任务
13. `generated_contents` — 生成内容
14. `content_citations` — 内容引用追踪
15. `share_links` — 分享链接
16. `report_snapshots` — 报告快照
17. `report_access_logs` — 报告访问日志
18. `audit_logs` — 操作审计日志
19. `events` — 事件表
20. `cost_tracking` — 成本追踪

**所有表共性字段:** `id UUID PK`, `created_at TIMESTAMPTZ`, 业务表含 `client_id UUID FK`

#### Day 2-3: 认证 + 多租户

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/models/user.py` | `User` SQLAlchemy 模型 |
| `backend/app/models/merchant.py` | `Merchant` 模型 |
| `backend/app/models/client.py` | `Client` 模型 |
| `backend/app/schemas/auth.py` | `LoginRequest`, `TokenResponse`, `UserCreate` |
| `backend/app/auth/jwt.py` | JWT 编解码 |
| `backend/app/auth/routes.py` | `POST /auth/login`, `POST /auth/refresh` |
| `backend/app/auth/middleware.py` | `get_current_user` 依赖 |
| `backend/app/deps.py` | `get_current_client_id`, 多租户过滤依赖 |

**`backend/app/auth/jwt.py` 关键函数:**

```python
def create_access_token(user_id: str, role: str, client_ids: list[str]) -> str
def decode_token(token: str) -> TokenPayload
```

**`backend/app/deps.py` 多租户隔离:**

```python
async def get_current_user(token: str = Depends(oauth2_scheme)) -> User
    """从 JWT 解码获取当前用户"""

async def require_admin(user: User = Depends(get_current_user)) -> User
    """要求 admin 角色"""

async def get_current_client_id(
    client_id: str,  # 从路径参数获取
    user: User = Depends(get_current_user)
) -> str
    """校验用户有权访问该 client_id"""
```

**`UserRole` 枚举:** `admin` (服务商全部权限) / `viewer` (客户只读报告)

#### Day 3-4: 事件总线 + Celery

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/events.py` | `EventBus` 类 — 基于 PostgreSQL events 表 + Celery |
| `backend/celery_app.py` | Celery 实例 + Beat 调度 + 任务发现 |
| `backend/app/models/event.py` | `Event` SQLAlchemy 模型 |

**`backend/app/events.py` 关键接口:**

```python
class EventBus:
    _handlers: dict[str, list[Callable]]

    async def emit(self, event_type: str, payload: dict) -> str
        """写入 events 表 + 触发 Celery 任务处理"""

    def subscribe(self, event_type: str, handler: Callable) -> None
        """注册事件处理器"""

    async def process(self, event_id: str) -> None
        """处理单个事件，调用所有已注册 handler"""

# 核心事件类型 (10个):
EVENT_TYPES = [
    "collection_completed",
    "score_updated",
    "score_anomaly",
    "critical_issue_found",
    "task_verified",
    "task_underperformed",
    "competitor_change",
    "reverse_insight_updated",
    "format_change_detected",
    "content_cited",
]
```

**`backend/celery_app.py` 关键配置:**

```python
app = Celery("geo_saas", broker=settings.REDIS_URL)
app.conf.beat_schedule = {
    "daily-collection":       crontab(hour=2, minute=0),
    "weekly-reverse-analysis": crontab(day_of_week=1, hour=4),
    "weekly-report-snapshot":  crontab(day_of_week=1, hour=6),
}
app.autodiscover_tasks(["app.modules.collector.tasks", ...])
```

#### Day 4-5: 共享服务 + 质量关卡 + 成本控制

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/core/llm_client.py` | OpenAI 兼容 LLM 客户端封装 |
| `backend/app/core/cost_controller.py` | 每日调用限额控制 |
| `backend/app/core/quality_gate.py` | 数据质量关卡 |
| `backend/app/models/cost_tracking.py` | `CostTracking` 模型 |

**`backend/app/core/llm_client.py`:**

```python
class LLMClient:
    def __init__(self, settings: Settings):
        self.client = OpenAI(
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
        )
        self.model = settings.LLM_MODEL

    async def chat(self, system: str, user: str, **kwargs) -> str
        """单轮对话"""

    async def chat_json(self, system: str, user: str, schema: type) -> dict
        """JSON 模式输出"""
```

**`backend/app/core/cost_controller.py`:**

```python
class CostController:
    async def check_limit(self, client_id: str, cost_type: str) -> bool
    async def record_usage(self, client_id: str, cost_type: str, quantity: int = 1) -> None
    async def get_daily_summary(self, client_id: str) -> dict
```

**`backend/app/core/quality_gate.py`:**

```python
class DataQualityGate:
    def validate_collection(self, result: CollectionResult) -> bool
    def validate_score_change(self, old: float, new: float) -> bool
    def validate_task_generation(self, tasks: list) -> list
```

---

### 2.2 第2周: ① AI搜索采集器

#### Day 1-2: 适配器架构 + 豆包/通义适配器

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/collector/__init__.py` | 模块初始化 |
| `backend/app/modules/collector/base.py` | `SearchAdapter` 抽象基类 + `RawSearchResult` 数据类 |
| `backend/app/modules/collector/doubao.py` | `DoubaoAdapter` — Playwright 豆包采集 |
| `backend/app/modules/collector/tongyi.py` | `TongyiAdapter` — API优先 + Playwright兜底 |
| `backend/app/modules/collector/dual_channel.py` | `DualChannelAdapter` — API/Playwright 双通道 |
| `backend/app/modules/collector/session_manager.py` | 浏览器会话/cookie 管理 |
| `backend/app/modules/collector/mention_extractor.py` | 品牌提及 NLP 提取 |
| `backend/app/models/collection_result.py` | `CollectionResult` SQLAlchemy 模型 |
| `backend/app/models/keyword.py` | `Keyword` 模型 |
| `backend/app/schemas/collector.py` | 请求/响应 Pydantic 模型 |

**`backend/app/modules/collector/base.py` 关键接口:**

```python
class SearchAdapter(ABC):
    @abstractmethod
    async def query(self, keyword: str, location: dict | None = None) -> RawSearchResult: ...
    @abstractmethod
    async def parse(self, page: Page) -> RawSearchResult: ...
    @abstractmethod
    async def health_check(self) -> AdapterStatus: ...

@dataclass
class RawSearchResult:
    engine: str              # doubao / tongyi
    keyword: str
    raw_text: str            # AI 完整回答
    mentions: list[MentionInfo]
    cited_sources: list[SourceRef]
    related_queries: list[str]
    position_info: dict
    query_time: datetime
    screenshot_path: str
    dom_fingerprint: str
    location: dict | None
    raw_html: str

@dataclass
class MentionInfo:
    brand_name: str
    position: int            # 在文本中的字符位置
    context: str             # 前后50字上下文
    sentiment: str           # positive/neutral/negative

@dataclass
class AdapterStatus:
    engine: str
    is_healthy: bool
    success_rate_24h: float
    degradation_level: int   # 0-4
```

**`backend/app/modules/collector/mention_extractor.py`:**

```python
class MentionExtractor:
    def __init__(self, merchant_names: list[str], competitor_names: list[str]): ...

    def extract(self, text: str) -> list[MentionInfo]
        """从 AI 回答文本中提取品牌提及"""

    def _fuzzy_match(self, text: str, name: str) -> list[tuple[int, int]]
        """模糊匹配品牌名（处理简称/别名）"""
```

#### Day 3-4: 采集策略 + 调度 + 降级

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/collector/strategy.py` | 分层采集频率 + 变化检测优化 |
| `backend/app/modules/collector/scheduler.py` | 分布式时间调度 + 最小间隔控制 |
| `backend/app/modules/collector/degradation.py` | 五级降级策略 |
| `backend/app/modules/collector/location.py` | 位置模拟管理 |
| `backend/app/modules/collector/format_detector.py` | 引擎页面格式变化检测 |
| `backend/app/modules/collector/sla.py` | 采集健康度 SLA 监控 |

**`backend/app/modules/collector/strategy.py` 关键函数:**

```python
COLLECTION_TIERS = {"T1_transaction": ..., "T2_comparison": ..., "T3_info": ...}

def should_collect(keyword: Keyword, history: list[CollectionResult]) -> bool
    """基于历史稳定性决定是否需要采集"""

def get_collection_frequency(keyword: Keyword) -> str
    """根据意图层级返回采集频率"""
```

**`backend/app/modules/collector/degradation.py`:**

```python
class DegradationManager:
    LEVELS = {0: "正常", 1: "降频", 2: "代理IP", 3: "切换账号", 4: "人工介入"}

    async def get_current_level(self, engine: str) -> int
    async def escalate(self, engine: str) -> int
    async def deescalate(self, engine: str) -> int
```

#### Day 5: Celery 任务 + API 路由

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/collector/tasks.py` | Celery 任务: `collect_for_client`, `collect_single_keyword` |
| `backend/app/modules/collector/routes.py` | REST API: trigger, status, results, health |
| `backend/app/modules/collector/service.py` | 业务逻辑编排层 |

**`backend/app/modules/collector/tasks.py`:**

```python
@celery_app.task(bind=True, max_retries=3)
def collect_for_client(self, client_id: str) -> dict
    """采集一个客户的所有关键词（每日 pipeline 入口）"""

@celery_app.task(bind=True, max_retries=2)
def collect_single_keyword(self, client_id: str, keyword_id: str, engine: str) -> dict
    """采集单个关键词的单个引擎"""

@celery_app.task
def run_daily_pipeline() -> None
    """每日凌晨2点: 遍历所有活跃客户，触发采集链"""
```

**`backend/app/modules/collector/routes.py` 端点:**

```python
POST /api/v1/collection/trigger           # 手动触发采集
GET  /api/v1/collection/status             # 采集状态
GET  /api/v1/collection/results/{client_id}  # 采集结果列表
GET  /api/v1/collection/health             # 各引擎 SLA 状态
```

---

### 2.3 第3周: ② 信源采集与分析

#### Day 1-2: 平台采集器

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/source_analyzer/__init__.py` | 模块初始化 |
| `backend/app/modules/source_analyzer/base.py` | `PlatformScraper` 抽象基类 |
| `backend/app/modules/source_analyzer/scrapers/baidu_map.py` | 百度地图采集器 (Must Have) |
| `backend/app/modules/source_analyzer/scrapers/dianping.py` | 大众点评采集器 (Must Have) |
| `backend/app/modules/source_analyzer/scrapers/baidu_baike.py` | 百度百科采集器 (Must Have) |
| `backend/app/modules/source_analyzer/scrapers/meituan.py` | 美团采集器 (Phase 4 补充) |
| `backend/app/modules/source_analyzer/scrapers/xiaohongshu.py` | 小红书采集器 (Phase 4 补充) |
| `backend/app/modules/source_analyzer/scrapers/zhihu.py` | 知乎采集器 (Phase 4 补充) |
| `backend/app/models/source_record.py` | `SourceRecord` SQLAlchemy 模型 |
| `backend/app/schemas/source.py` | Pydantic 模型 |

**`backend/app/modules/source_analyzer/base.py`:**

```python
class PlatformScraper(ABC):
    platform: str
    fields: list[str]
    importance: str  # high/medium

    @abstractmethod
    async def scrape(self, merchant: Merchant) -> dict[str, str | None]: ...

    @abstractmethod
    async def health_check(self) -> bool: ...

PLATFORMS = {
    "baidu_map":   {"importance": "high",   "fields": [...]},
    "dianping":    {"importance": "high",   "fields": [...]},
    "baidu_baike": {"importance": "high",   "fields": [...]},
    "meituan":     {"importance": "high",   "fields": [...]},
    "xiaohongshu": {"importance": "medium", "fields": [...]},
    "zhihu":       {"importance": "medium", "fields": [...]},
}
```

#### Day 3-4: 一致性检测 + 变化检测

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/source_analyzer/consistency.py` | `ConsistencyChecker` — 字段级一致性对比 |
| `backend/app/modules/source_analyzer/change_detector.py` | `SourceChangeDetector` — 变化检测 |
| `backend/app/modules/source_analyzer/service.py` | 业务编排 |

**`backend/app/modules/source_analyzer/consistency.py`:**

```python
class ConsistencyChecker:
    def compare_field(self, field: str, values: dict[str, str], ground_truth: str) -> ConsistencyResult
        """字段级比较: consistent / minor_diff / semantic_ok / wrong / missing"""

    def fuzzy_match(self, a: str, b: str) -> float
        """编辑距离匹配"""

    async def semantic_match(self, a: str, b: str) -> float
        """LLM 语义匹配（地址等复杂字段）"""

    def get_overall_consistency(self, client_id: str) -> float
        """加权一致性分数 (0-1)"""
```

#### Day 5: Celery 任务 + API 路由

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/source_analyzer/tasks.py` | Celery 任务 |
| `backend/app/modules/source_analyzer/routes.py` | REST API |

**端点:**

```python
GET  /api/v1/sources/{client_id}/overview     # 信源覆盖全景
GET  /api/v1/sources/{client_id}/consistency   # 一致性结果
GET  /api/v1/sources/{client_id}/changes       # 变化记录
POST /api/v1/sources/{client_id}/refresh       # 手动触发
```

---

## 3. Phase 2: 分析层 (第4-6周)

### 3.1 第4周: ③ 逆向分析引擎

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/reverse_engine/__init__.py` | 模块初始化 |
| `backend/app/modules/reverse_engine/experiment.py` | `ControlledExperiment` — 控制变量实验框架 |
| `backend/app/modules/reverse_engine/model.py` | `RankingFactorModel` — 线性回归 + XGBoost |
| `backend/app/modules/reverse_engine/rag_reverser.py` | `RAGSourceReverser` — 信源逆向（指纹比对+时效性探测） |
| `backend/app/modules/reverse_engine/scheduler.py` | ROI 驱动实验调度 |
| `backend/app/modules/reverse_engine/cross_client.py` | 跨客户数据池化（匿名聚合） |
| `backend/app/modules/reverse_engine/feedback.py` | 反馈闭环 — 任务效果修正因子权重 |
| `backend/app/modules/reverse_engine/service.py` | 业务编排 |
| `backend/app/modules/reverse_engine/tasks.py` | Celery 任务: `run_reverse_analysis` |
| `backend/app/modules/reverse_engine/routes.py` | REST API |
| `backend/app/models/reverse_model.py` | `ReverseModel` SQLAlchemy 模型 |
| `backend/app/schemas/reverse.py` | Pydantic 模型 |

**端点:**

```
GET  /api/v1/reverse/{engine}/factors
GET  /api/v1/reverse/{engine}/sources
GET  /api/v1/reverse/{engine}/experiments
POST /api/v1/reverse/{engine}/run-experiment
GET  /api/v1/reverse/insights/timeline
```

### 3.2 第5周: ④ 诊断评分引擎

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/scoring/__init__.py` | 模块初始化 |
| `backend/app/modules/scoring/dimensions/visibility.py` | AI可见度评分 (30分) |
| `backend/app/modules/scoring/dimensions/source_health.py` | 信源健康度 (25分) |
| `backend/app/modules/scoring/dimensions/ranking.py` | 排名竞争力 (20分) |
| `backend/app/modules/scoring/dimensions/content_fit.py` | 内容适配度 (15分) |
| `backend/app/modules/scoring/dimensions/trend.py` | 趋势动量 (10分) |
| `backend/app/modules/scoring/calculator.py` | 总分计算 + 分引擎独立评分 + 加权汇总 |
| `backend/app/modules/scoring/smoother.py` | 分数防抖平滑（滑动窗口） |
| `backend/app/modules/scoring/confidence.py` | 置信度标注 |
| `backend/app/modules/scoring/anomaly.py` | 异常检测 + 维度级归因 |
| `backend/app/modules/scoring/benchmark.py` | 行业基准排名 |
| `backend/app/modules/scoring/dynamic_weights.py` | 基于逆向洞察的动态权重调整 |
| `backend/app/modules/scoring/diagnostics.py` | 诊断问题自动生成 |
| `backend/app/modules/scoring/breakdown_tree.py` | 评分分解树（可钻穿到诊断问题） |
| `backend/app/modules/scoring/marginal.py` | 边际收益感知 |
| `backend/app/modules/scoring/service.py` | 业务编排 |
| `backend/app/modules/scoring/tasks.py` | Celery 任务 |
| `backend/app/modules/scoring/routes.py` | REST API |
| `backend/app/models/score_history.py` | `ScoreHistory` 模型 |
| `backend/app/models/diagnostic_issue.py` | `DiagnosticIssue` 模型 |
| `backend/app/schemas/scoring.py` | Pydantic 模型 |

**端点:**

```
GET  /api/v1/clients/{id}/score
GET  /api/v1/clients/{id}/score/history
GET  /api/v1/clients/{id}/score/breakdown
GET  /api/v1/clients/{id}/score/benchmark
GET  /api/v1/clients/{id}/diagnostics
POST /api/v1/clients/{id}/score/refresh
```

### 3.3 第6周: ⑤ 竞对对比分析

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/competitor/__init__.py` | 模块初始化 |
| `backend/app/modules/competitor/identifier.py` | 竞对识别（指定+共现+同品类） |
| `backend/app/modules/competitor/comparison.py` | 多维对比矩阵 |
| `backend/app/modules/competitor/advantages.py` | 竞对优势拆解 + 追赶方案 |
| `backend/app/modules/competitor/query_map.py` | 查询词竞争热度图 |
| `backend/app/modules/competitor/win_rate.py` | 逐查询词胜负率追踪 |
| `backend/app/modules/competitor/strategy.py` | 竞对策略推断 |
| `backend/app/modules/competitor/fatigue.py` | 竞对疲劳检测 |
| `backend/app/modules/competitor/service.py` | 业务编排 |
| `backend/app/modules/competitor/tasks.py` | Celery 任务 |
| `backend/app/modules/competitor/routes.py` | REST API |
| `backend/app/models/competitor.py` | `Competitor` 模型 |
| `backend/app/schemas/competitor.py` | Pydantic 模型 |

**端点:**

```
GET  /api/v1/clients/{id}/competitors
POST /api/v1/clients/{id}/competitors
GET  /api/v1/clients/{id}/competitors/comparison
GET  /api/v1/clients/{id}/competitors/{cid}/advantages
GET  /api/v1/clients/{id}/competitors/query-competition
GET  /api/v1/clients/{id}/competitors/changes
GET  /api/v1/clients/{id}/competitors/catch-up-plan
```

---

## 4. Phase 3: 执行+交付层 (第7-9周)

### 4.1 第7周: ⑥ 优化任务引擎

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/task_engine/__init__.py` | 模块初始化 |
| `backend/app/modules/task_engine/generator.py` | 任务自动生成（从④⑤触发） |
| `backend/app/modules/task_engine/priority.py` | ROI 驱动优先级计算 |
| `backend/app/modules/task_engine/state_machine.py` | 任务状态机 (pending→done→verified) |
| `backend/app/modules/task_engine/verifier.py` | 效果验证闭环 |
| `backend/app/modules/task_engine/sprint.py` | Sprint 批次管理（≤5任务/Sprint） |
| `backend/app/modules/task_engine/dedup.py` | 任务去重与合并 |
| `backend/app/modules/task_engine/templates.py` | 任务模板库 |
| `backend/app/modules/task_engine/feasibility.py` | 可行性预评估 |
| `backend/app/modules/task_engine/validity.py` | 任务失效检测 |
| `backend/app/modules/task_engine/workload.py` | 服务商工作量均衡 |
| `backend/app/modules/task_engine/service.py` | 业务编排 |
| `backend/app/modules/task_engine/tasks.py` | Celery 任务 |
| `backend/app/modules/task_engine/routes.py` | REST API |
| `backend/app/models/optimization_task.py` | `OptimizationTask` 模型 |
| `backend/app/schemas/task.py` | Pydantic 模型 |

**端点:**

```
GET  /api/v1/clients/{id}/tasks
GET  /api/v1/clients/{id}/tasks/sprints
POST /api/v1/clients/{id}/tasks/{tid}/start
POST /api/v1/clients/{id}/tasks/{tid}/complete
GET  /api/v1/clients/{id}/tasks/effectiveness
GET  /api/v1/admin/workload
```

### 4.2 第8周: ⑦ AI内容生成器

**需要创建的文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/content_gen/__init__.py` | 模块初始化 |
| `backend/app/modules/content_gen/prompt_builder.py` | Prompt 模板体系（百科/知乎/小红书/商户简介） |
| `backend/app/modules/content_gen/generator.py` | LLM 调用 + 变体生成 |
| `backend/app/modules/content_gen/quality_checker.py` | 质量检测（事实/关键词/查重/合规/AI痕迹/敏感） |
| `backend/app/modules/content_gen/sensitive_filter.py` | 敏感内容防护 |
| `backend/app/modules/content_gen/ai_trace.py` | AI 痕迹检测 |
| `backend/app/modules/content_gen/calendar.py` | 内容发布日历 |
| `backend/app/modules/content_gen/freshness.py` | 内容保鲜监控 |
| `backend/app/modules/content_gen/service.py` | 业务编排 |
| `backend/app/modules/content_gen/tasks.py` | Celery 任务 |
| `backend/app/modules/content_gen/routes.py` | REST API |
| `backend/app/models/generated_content.py` | `GeneratedContent` 模型 |
| `backend/app/models/content_citation.py` | `ContentCitation` 模型 |
| `backend/app/schemas/content.py` | Pydantic 模型 |

**端点:**

```
POST /api/v1/content/generate
GET  /api/v1/content/{id}/variants
POST /api/v1/content/{id}/approve
POST /api/v1/content/{id}/publish
GET  /api/v1/clients/{id}/content/calendar
GET  /api/v1/clients/{id}/content/effectiveness
```

### 4.3 第9周: ⑧ 客户报告门户

**后端文件:**

| 文件 | 职责 |
|------|------|
| `backend/app/modules/report/__init__.py` | 模块初始化 |
| `backend/app/modules/report/share_link.py` | 分享链接管理（CRUD + 权限 + 密码 + 过期） |
| `backend/app/modules/report/data_assembler.py` | 报告数据汇总（从各模块聚合） |
| `backend/app/modules/report/insights.py` | 自动洞察生成（Top 5 洞察） |
| `backend/app/modules/report/summary.py` | 自动摘要（LLM 100字摘要） |
| `backend/app/modules/report/snapshot.py` | 报告快照与对比 |
| `backend/app/modules/report/access_tracker.py` | 报告访问追踪 |
| `backend/app/modules/report/service.py` | 业务编排 |
| `backend/app/modules/report/routes.py` | REST API |
| `backend/app/models/share_link.py` | `ShareLink` 模型 |
| `backend/app/models/report_snapshot.py` | `ReportSnapshot` 模型 |
| `backend/app/schemas/report.py` | Pydantic 模型 |

**前端文件 (Next.js 14 App Router):**

| 文件 | 职责 |
|------|------|
| `frontend/src/app/layout.tsx` | 根布局 |
| `frontend/src/app/page.tsx` | 登录页 |
| `frontend/src/app/dashboard/layout.tsx` | 管理后台布局（侧边栏+导航） |
| `frontend/src/app/dashboard/page.tsx` | 多客户总览 |
| `frontend/src/app/dashboard/clients/[id]/page.tsx` | 客户详情入口 |
| `frontend/src/app/report/[token]/layout.tsx` | 报告布局（无需登录） |
| `frontend/src/app/report/[token]/page.tsx` | 报告总览仪表板 |
| `frontend/src/app/report/[token]/visibility/page.tsx` | AI可见度详情 |
| `frontend/src/app/report/[token]/sources/page.tsx` | 信源健康详情 |
| `frontend/src/app/report/[token]/competitors/page.tsx` | 竞对对比 |
| `frontend/src/app/report/[token]/tasks/page.tsx` | 优化进度 |
| `frontend/src/app/report/[token]/trends/page.tsx` | 趋势与预测 |
| `frontend/src/components/charts/ScoreTrendLine.tsx` | 分数趋势线图 (ECharts) |
| `frontend/src/components/charts/RadarChart.tsx` | 维度雷达图 |
| `frontend/src/components/charts/HeatMap.tsx` | 查询词热力图 |
| `frontend/src/components/charts/ComparisonMatrix.tsx` | 信源/竞对对比矩阵 |
| `frontend/src/components/charts/GanttChart.tsx` | Sprint甘特图 |
| `frontend/src/components/ScoreBreakdownTree.tsx` | 评分分解树 |
| `frontend/src/components/InsightCard.tsx` | 洞察卡片 |
| `frontend/src/lib/api.ts` | API 客户端封装 |
| `frontend/src/lib/types.ts` | 共享类型定义 |

---

## 5. Phase 4: 全局优化 (第10-12周)

### 5.1 第10周: 跨模块联调

- 事件驱动全链路打通（采集→评分→任务→验证闭环）
- 知识图谱 `merchants.extra_info` JSONB 数据流验证
- 客户入驻 5 步流程端到端实现
- 端到端测试覆盖关键路径
- 入驻流程文件:
  - `backend/app/modules/onboarding/__init__.py`
  - `backend/app/modules/onboarding/service.py`
  - `backend/app/modules/onboarding/routes.py`
  - `backend/app/schemas/onboarding.py`

### 5.2 第11周: 高级功能

- 查询词自动发现（AI相关问题 + 竞对词 + LLM扩展）
- 内容→引用精确归因 (`CitationTracker`)
- 客户生命周期模式切换 (attack/maintain/emergency)
- 优化成果月报自动生成
- 服务商多客户总览仪表板
- 文件:
  - `backend/app/modules/collector/auto_discovery.py`
  - `backend/app/modules/report/citation_tracker.py`
  - `backend/app/modules/report/lifecycle.py`
  - `backend/app/modules/report/outcome_report.py`
  - `frontend/src/app/dashboard/overview/page.tsx`

### 5.3 第12周: 上线准备

- 系统健康仪表板 (`/admin/health`)
- 成本控制验证（每日限额实际生效）
- 数据备份验证（pg_dump 恢复测试）
- 首批客户入驻测试（模拟5个客户全流程）
- Bug 修复与性能优化
- 白标支持完善
- 文件:
  - `frontend/src/app/dashboard/admin/health/page.tsx`
  - `frontend/src/app/dashboard/admin/costs/page.tsx`
  - `backend/scripts/backup.sh`
  - `backend/scripts/seed_test_data.py`

---

## 6. 风险点与技术决策

### 6.1 采集器反爬对策

| 风险 | 对策 | 优先级 |
|------|------|--------|
| 豆包/通义页面结构变化 | `FormatChangeDetector` DOM指纹检测，变化时暂停+告警 | P0 |
| 请求频率过高被封 | 分布式调度 + 5分钟最小间隔 + 随机抖动 | P0 |
| Cookie/Session 过期 | `SessionManager` 自动检测+重新登录+cookie持久化 | P0 |
| 通义有API但豆包没有 | `DualChannelAdapter` API优先+Playwright兜底 | P1 |
| IP 被封禁 | 五级降级策略，Level 2 启用代理IP | P1 |
| Playwright 并发内存溢出 | Semaphore 限制并发数=4，单实例超时60s自动回收 | P0 |

**决策**: 通义千问优先走官方 API（更稳定、更快），豆包走 Playwright。两个引擎的适配器实现完全隔离，通过 `SearchAdapter` 接口统一。`collector/scheduler.py` 使用 `asyncio.Semaphore(4)` 限制 Playwright 并发实例数，防止单机内存不足。

### 6.2 LLM 客户端方案

**决策**: 使用 `openai` Python SDK 的 OpenAI 兼容模式。

```python
# 用户通过环境变量配置任意 OpenAI 兼容提供商
LLM_BASE_URL=https://your-provider.com/v1
LLM_API_KEY=sk-xxx
LLM_MODEL=your-model
```

- 不绑定特定 LLM 供应商
- 支持 DeepSeek、通义千问 API、Moonshot 等国产模型
- `LLMClient` 封装层统一处理重试、超时、成本记录

### 6.3 事件总线实现

**决策**: PostgreSQL `events` 表 + Celery（不用 Kafka/RabbitMQ）。

理由:
- 5-20 客户规模，事件量极小，Kafka 是过度设计
- PostgreSQL 事件表提供持久化和可查询性
- Celery 已经用于任务队列，复用作为事件消费者
- 事件处理失败可重试（events 表记录状态）

### 6.4 多租户隔离策略

**决策**: 行级隔离（所有业务表含 `client_id` FK），查询层统一过滤。

实现:
- 每个 API 端点通过 `get_current_client_id` 依赖注入校验权限
- JWT payload 含 `client_ids: list[str]`，admin 可访问所有客户
- viewer 只能访问关联的 client_id
- 测试: 自动化跨租户访问测试（用 ClientA token 请求 ClientB 数据，预期 403）

### 6.5 数据库迁移策略

**决策**: Alembic 管理迁移，异步模式（asyncpg）。

- 初始迁移包含全部 20 张表（一次性创建，避免频繁迁移）
- 后续迁移按需增量添加
- 生产环境迁移前自动备份

---

## 7. 测试策略

### 7.1 各模块关键测试用例

#### ⓪ 基础设施

| 测试 | 类型 | 验收标准 |
|------|------|----------|
| JWT 编解码正确性 | 单元 | token 编码后解码一致 |
| 过期 token 拒绝 | 单元 | 过期 token 返回 401 |
| admin 访问所有客户 | 集成 | admin token 可查所有 client_id |
| viewer 跨租户隔离 | 集成 | viewer 访问非关联客户返回 403 |
| 事件发布→处理链路 | 集成 | emit 事件后 handler 被调用 |
| 成本控制限额 | 集成 | 达到限额后返回 false |

#### ① AI搜索采集器

| 测试 | 类型 | 验收标准 |
|------|------|----------|
| 品牌提及提取准确率 | 单元 | 已知文本提取结果匹配 |
| DOM指纹变化检测 | 单元 | 模拟结构变化触发告警 |
| 降级策略升级 | 单元 | 成功率下降触发正确级别 |
| 采集结果写入DB | 集成 | 采集后 collection_results 有记录 |
| 采集健康度SLA | 集成 | 低成功率返回正确状态 |

#### ② 信源分析

| 测试 | 类型 | 验收标准 |
|------|------|----------|
| 字段一致性比对 | 单元 | 相同/相似/不同正确分类 |
| 模糊匹配 (fuzzy_match) | 单元 | "010-12345678" vs "01012345678" → minor_diff |
| 变化检测 | 单元 | 字段值变化正确识别 |
| 一致性分数计算 | 集成 | 分数在0-1范围且合理 |

#### ④ 评分引擎

| 测试 | 类型 | 验收标准 |
|------|------|----------|
| 各维度评分范围 | 单元 | 可见度≤30, 信源≤25, 排名≤20, 内容≤15, 趋势≤10 |
| 总分 = 加权求和 | 单元 | 总分 = Σ(维度分×权重) |
| 分数防抖平滑 | 单元 | 滑动窗口计算正确 |
| 置信度标注 | 单元 | 样本不足时标注 "low" |
| 异常检测触发 | 单元 | 超过2σ触发告警 |
| 评分计算延迟 | 性能 | < 30秒/客户 |

### 7.2 测试工具链

```
pytest + pytest-asyncio   — 后端单元/集成测试
httpx.AsyncClient         — API 端点测试
testcontainers            — 测试用 PostgreSQL/Redis 容器
factory_boy               — 测试数据工厂
playwright (pytest)       — 采集器 E2E 测试
vitest                    — 前端单元测试
Playwright (Node)         — 前端 E2E 测试
```

### 7.3 测试文件组织

```
backend/tests/
├── conftest.py              # 共享 fixtures (db session, test client, auth tokens)
├── factories.py             # factory_boy 数据工厂
├── test_auth/
│   ├── test_jwt.py
│   └── test_routes.py
├── test_collector/
│   ├── test_mention_extractor.py
│   ├── test_degradation.py
│   ├── test_format_detector.py
│   └── test_routes.py
├── test_source_analyzer/
│   ├── test_consistency.py
│   ├── test_change_detector.py
│   └── test_routes.py
├── test_scoring/
│   ├── test_visibility.py
│   ├── test_source_health.py
│   ├── test_calculator.py
│   ├── test_smoother.py
│   └── test_routes.py
└── ...
```

### 7.4 覆盖率目标

- 单元测试: ≥ 80%
- 集成测试: 关键 API 路由 100% 覆盖
- E2E: 客户入驻流程 + 报告查看流程

---

## 附录A: Phase 1 每日计划

```
第1周 ⓪ 基础设施
  Day 1: docker-compose.yml + .env + backend Dockerfile + requirements.txt
  Day 2: config.py + database.py + Alembic 初始迁移(20张表) + main.py 骨架
  Day 3: User/Merchant/Client 模型 + JWT 认证 + 登录API + 多租户依赖
  Day 4: 事件总线(EventBus) + Celery 配置 + Beat 调度 + 知识图谱服务
  Day 5: LLM客户端 + 成本控制 + 质量关卡 + 认证单元/集成测试

第2周 ① AI搜索采集器
  Day 1: SearchAdapter 基类 + RawSearchResult + MentionInfo 数据类
  Day 2: DoubaoAdapter (Playwright) + TongyiAdapter (API+Playwright)
  Day 3: SessionManager + DualChannelAdapter + MentionExtractor + Semaphore并发控制
  Day 4: 采集策略(分层频率) + 调度器 + 五级降级 + 格式变化检测
  Day 5: Celery 任务 + API 路由(4个端点) + 采集器单元/集成测试

第3周 ② 信源采集与分析（仅 Must Have 3个平台）
  Day 1: PlatformScraper 基类 + 百度地图采集器
  Day 2: 大众点评采集器 + 百度百科采集器
  Day 3: ConsistencyChecker (字段级一致性) + 模糊匹配 + 语义匹配
  Day 4: SourceChangeDetector + 业务编排 service
  Day 5: Celery 任务 + API 路由(4个端点) + 信源分析单元/集成测试
```

## 附录B: 前端并行开发计划

> **重要**: 前端不应推迟到第9周集中开发。从 Phase 2 起前后端并行推进。

```
第1周: (无前端)
第2周: (无前端)
第3周: 前端脚手架
  - Next.js 14 项目初始化 + App Router + TailwindCSS + ECharts
  - API 客户端封装 (lib/api.ts)
  - 共享类型定义 (lib/types.ts)
  - 登录页 + 布局框架

第5周: 评分相关前端（与后端④同步）
  - ScoreTrendLine 趋势图组件
  - RadarChart 雷达图组件
  - ScoreBreakdownTree 分解树组件

第6周: 竞对相关前端（与后端⑤同步）
  - ComparisonMatrix 对比矩阵组件
  - HeatMap 热力图组件

第7周: 任务相关前端（与后端⑥同步）
  - GanttChart 甘特图组件
  - 任务列表/Sprint 视图

第8周: 内容相关前端（与后端⑦同步）
  - 内容生成表单 + 变体预览
  - 内容日历视图

第9周: 报告门户页面（与后端⑧同步）
  - 分享链接报告所有页面 (report/[token]/*)
  - 响应式布局 (手机优先)
  - 报告总览仪表板

第10周: 管理后台
  - 多客户总览 (dashboard/overview)
  - 客户详情入口
  - 系统健康页面
```

## 附录C: Phase 2-4 逆向分析模块拆分

> 第4周工作量调整: 将高级功能推迟到 Phase 4

```
第4周实际范围（核心功能）:
  - ControlledExperiment 实验框架
  - RankingFactorModel 线性回归（XGBoost 可选，样本不足时不启用）
  - RAGSourceReverser 信源逆向（指纹比对）
  - 基础 API 路由

推迟到第11周:
  - CrossClientDataPool 跨客户数据池化（需5+同品类客户）
  - 反馈闭环（需任务验证数据积累）
  - SHAP 解释（需足够样本）
  - ROI 驱动实验调度（初期手动触发）
```
