# Blueprint: Phase 1 — 基础设施 + 采集层

> 目标: 从空仓库到可运行的后端服务，含 JWT 认证、数据库、事件总线、AI 搜索采集器、信源分析
> 生成时间: 2026-04-12
> 模式: 直接模式（无 GitHub CLI，edit-in-place）
> 步骤数: 9 | 串行: 7 | 可并行: Step 7+8
> 审查状态: 已通过对抗审查 (v2) + 架构审查加固 (v3) + Critic 全方位审查加固 (v4) + 官方文档验证 (v5)
>
> **⚠️ 权威声明**: 本 Blueprint 是 Phase 1 的**唯一执行权威**。当本文档与 `docs/implementation-plan.md` 存在冲突时，以本文档为准。具体差异：
> - Base 类定义在 `models/base.py`（非 `database.py`）
> - `alembic.ini` 位于 `backend/alembic.ini`（非 `backend/alembic/alembic.ini`）
> - Phase 1 不创建美团/小红书/知乎采集器（推迟到 Phase 4）
> - 步骤粒度以本文档的 9 步为准（非 implementation-plan 的按天划分）

---

## 依赖图

```
[1] Docker+环境 → [2a] 核心模型 → [2b] 业务模型+迁移
                                                       ↓
                                                [3] 认证+多租户（修改 main.py）
                                                       ↓
                                                [4] 事件总线+Celery（修改 main.py + celery_app.py）
                                                       ↓
                                                [5] 共享服务层
                                                 ↙            ↘
                                    [6] 采集器核心          [8] 信源分析
                                         ↓                  (与 Step 7 可并行)
                                    [7] 采集策略+调度+Celery任务

注意: Step 3 和 Step 4 均依赖 Step 2b，两者串行执行（因共享修改 main.py）。
      Step 7 和 Step 8 可并行（产出分别在 collector/ 和 source_analyzer/，无共享文件冲突）。
      celery_app.py 使用动态 autodiscover（扫描 app.modules/*/tasks.py），Step 7/8 各自创建 tasks.py 即可被发现，无需修改 celery_app.py，彻底消除并行写冲突。
```

---

## Step 1: Docker Compose + 环境配置

**模型层级**: default
**预计文件**: 8 个源文件（不含测试）
**回滚策略**: 删除创建的文件

### 上下文摘要

创建 Docker Compose 开发环境（PostgreSQL 16 + Redis 7 + 后端 + Celery），以及 Python 后端项目脚手架。这是整个项目的地基，后续所有步骤都依赖于此。

### Windows 开发环境注意事项（Critic 审查加固）

本项目开发环境为 **Windows 11**，以下事项必须在 Step 1 中处理：

1. **Docker Desktop**: 需安装 Docker Desktop for Windows（WSL2 后端），确保 `docker compose` 命令可用
2. **Celery Windows 兼容**: Celery 不支持 Windows 的 `prefork` pool。使用 `--pool gevent`（Celery 5.4+ 推荐，原生支持 async def 任务）。docker-compose.yml 中 celery_worker 命令：`celery -A celery_app worker --pool gevent -c 20`
3. **Playwright 容器依赖**: `Dockerfile` 中必须包含 `RUN playwright install --with-deps chromium`（安装 Chromium + 系统依赖）
4. **路径兼容**: 验证命令使用 Unix 风格路径（在 bash/WSL 中执行），Windows CMD 不兼容

### 任务清单

- [ ] 创建 `docker-compose.yml` — PostgreSQL 16 + Redis 7 + backend + celery_worker（`--pool gevent -c 20`）+ celery_beat 服务定义
- [ ] 创建 `.env.example` — 全部环境变量模板（DATABASE_URL, REDIS_URL, JWT_SECRET_KEY, LLM_BASE_URL/API_KEY/MODEL, **ALLOWED_ORIGINS**）
- [ ] 创建 `backend/Dockerfile` — Python 3.12 slim + `pip install` + `playwright install --with-deps chromium`
- [ ] 创建 `backend/requirements.txt` — 全部 Python 依赖（fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, pydantic, pydantic-settings, celery[redis,gevent], redis, playwright, openai, python-jose, passlib, httpx, slowapi, pytest, pytest-asyncio, pytest-cov, factory-boy, testcontainers[postgres], fakeredis[aioredis]）
- [ ] 创建 `backend/pyproject.toml` — pytest 配置（asyncio_mode = "auto", testpaths = ["tests"]）
- [ ] 创建 `backend/app/__init__.py` — 空文件
- [ ] 创建 `backend/app/main.py` — FastAPI 应用骨架（仅 health check 端点 `GET /health`）+ 结构化日志配置（`logging.config.dictConfig`，JSON 格式）
- [ ] 创建 `backend/app/config.py` — `Settings(BaseSettings)` 含全部环境变量（含 `ALLOWED_ORIGINS: list[str]`）

### 验证命令

```bash
cd geo-saas
docker compose config  # 验证 compose 文件语法（docker compose 自带 YAML 解析）
test -f backend/requirements.txt && echo "✅ requirements.txt"
test -f backend/app/main.py && echo "✅ main.py"
test -f backend/app/config.py && echo "✅ config.py"
test -f .env.example && echo "✅ .env.example"
# 复制 .env 供后续步骤使用
cp .env.example .env
```

### 退出标准

- `docker compose config` 无报错
- `backend/app/main.py` 可被 Python 解析
- `.env.example` 包含全部必需环境变量
- 所有文件无硬编码密钥

### 产出文件

```
docker-compose.yml
.env.example
backend/Dockerfile
backend/requirements.txt
backend/pyproject.toml
backend/app/__init__.py
backend/app/main.py
backend/app/config.py
```

---

## Step 2a: 数据库连接 + 核心实体模型

**模型层级**: default
**依赖**: Step 1
**预计文件**: 8 个源文件（不含测试）
**回滚策略**: 删除 database.py 和 models/ 目录

### 上下文摘要

创建数据库连接层和 4 个核心实体模型（merchants, merchant_relations, clients, users）。这些是所有业务模块的基础依赖。设计来自设计规格文档 `C:\Users\zouma\Desktop\GEO\docs\GEO-SaaS-设计规格文档-v1.md` 第3.2节。使用 async 模式（asyncpg）。

### 任务清单

- [ ] 创建 `backend/app/database.py` — 双 session 工厂设计:
  - `create_async_engine()` + `async_session_factory` (sessionmaker)
  - `async def get_session()` — FastAPI 依赖（yield AsyncSession），**带 RLS**：连接后自动执行 `SET LOCAL app.current_client_id = :client_id`（client_id 从 FastAPI 依赖注入获取）
  - `async def get_service_session(client_id: UUID | None = None)` — Celery 任务专用，**手动传入 client_id**。若传入 client_id 则设置 RLS 变量；若为 None 则使用 BYPASSRLS 角色（用于跨租户的系统级操作如事件处理）
  - 这两套 session 工厂解决了 RLS 与 Celery 的冲突：FastAPI 从 JWT 自动获取 client_id，Celery 任务显式传入
- [ ] 创建 `backend/app/models/__init__.py` — 导出 Base + 所有模型（后续步骤追加）
- [ ] 创建 `backend/app/models/base.py` — `class Base(DeclarativeBase)` + `class TimestampMixin`:
  - `id: Mapped[UUID]` PK, **`server_default=text("gen_random_uuid()")`**（PostgreSQL 16 原生支持，UUID 由数据库生成）
  - `created_at: Mapped[datetime]` **`server_default=func.now()`**
  - `updated_at: Mapped[datetime]` **`server_default=func.now()`**（注意：不使用 ORM 层 `onupdate`，改用 **PostgreSQL 触发器**确保原子 SQL 更新也能更新时间戳）
  - 在 Step 2b 迁移中创建 `set_updated_at()` 触发器函数 + 为所有 20 张表绑定 `BEFORE UPDATE` 触发器
- [ ] 创建 `backend/app/models/merchant.py` — merchants 表（name, category, city, district, address, phone, extra_info JSONB）
- [ ] 创建 `backend/app/models/merchant_relation.py` — merchant_relations 表（merchant_a_id FK, merchant_b_id FK, relation_type: competitor/category/area）
- [ ] 创建 `backend/app/models/client.py` — clients 表（merchant_id FK, mode: attack/maintain/emergency, config JSONB, onboarding_status）
- [ ] 创建 `backend/app/models/user.py` — users 表（username, hashed_password, role: admin/viewer, client_ids JSONB）
- [ ] 创建 `backend/app/models/keyword.py` — keywords 表（client_id FK, keyword, intent_tier: T1/T2/T3, cluster_id, seasonal_tags JSONB, status）

### 验证命令

```bash
cd geo-saas/backend
python -c "from app.models.base import Base; from app.models.merchant import Merchant; from app.models.client import Client; from app.models.user import User; from app.models.keyword import Keyword; print(f'Tables: {len(Base.metadata.tables)}')"
# 预期: Tables: 5 (merchants, merchant_relations, clients, users, keywords)
```

### 退出标准

- 5 张核心表可导入且关系正确
- TimestampMixin 被所有模型继承
- FK 约束: clients.merchant_id → merchants.id, keywords.client_id → clients.id
- JSONB 字段有 default

---

## Step 2b: 业务模型 + Alembic 迁移

**模型层级**: default
**依赖**: Step 2a
**预计文件**: 18 个源文件（15 个模型 + alembic.ini + env.py + 迁移脚本）
**回滚策略**: `alembic downgrade base`（需先启动 Docker DB），然后删除新增模型文件

### 上下文摘要

创建剩余 15 张业务表的模型，初始化 Alembic，生成一次性初始迁移（20 张表全部包含）。执行批次：先创建所有模型文件，再初始化 Alembic 并 autogenerate 迁移。设计来自设计规格文档 `C:\Users\zouma\Desktop\GEO\docs\GEO-SaaS-设计规格文档-v1.md` 第3.2节。迁移脚本必须同时实现 `upgrade()` 和 `downgrade()` 函数。

### 任务清单

**批次 1 — 数据采集相关模型（4个）:**
- [ ] `models/collection_result.py` — collection_results 表（client_id FK, keyword_id FK, engine, raw_text, mentions JSONB, cited_sources JSONB, dom_fingerprint, quality_check_passed, location JSONB）
- [ ] `models/source_record.py` — source_records 表（client_id FK, merchant_id FK, platform, field_name, field_value, consistency_status）
- [ ] `models/reverse_model.py` — reverse_models 表（engine, model_type, factors JSONB, shap_values JSONB, confidence, sample_size）
- [ ] `models/competitor.py` — competitors 表（client_id FK, competitor_name, source_type, is_confirmed）

**批次 2 — 评分+任务相关模型（4个）:**
- [ ] `models/score_history.py` — score_history 表（client_id FK, engine, total_score, dimension_scores JSONB, confidence_levels JSONB, raw_score, smoothed_score）
- [ ] `models/diagnostic_issue.py` — diagnostic_issues 表（client_id FK, dimension, severity, impact_score, fix_suggestion, fix_difficulty, expected_gain, status）
- [ ] `models/optimization_task.py` — optimization_tasks 表（client_id FK, source_type, source_id, title, category, priority, expected_gain, estimated_hours, roi_score, status 状态机, sprint_number, score_before/after, dependency_ids JSONB, feasibility_check JSONB）
- [ ] `models/generated_content.py` — generated_contents 表（client_id FK, task_id FK, platform, content_type, target_engine, content_text, variant_index, quality_check JSONB, ai_trace_flags JSONB, sensitive_flags JSONB, status）

**批次 3 — 报告+系统相关模型（7个）:**
- [ ] `models/content_citation.py` — content_citations 表（content_id FK, engine, query, cited_source_text, first_seen_at, last_seen_at）
- [ ] `models/share_link.py` — share_links 表（client_id FK, token UNIQUE, permissions JSONB, password_hash, expires_at, is_active）
- [ ] `models/report_snapshot.py` — report_snapshots 表（client_id FK, label, snapshot_data JSONB）
- [ ] `models/report_access_log.py` — report_access_logs 表（share_token, page, device_type, duration_seconds）
- [ ] `models/audit_log.py` — audit_logs 表（user_id, action, target_type, target_id, old_value/new_value JSONB）
- [ ] `models/event.py` — events 表（event_type, payload JSONB, status: pending/processed/failed, processed_at）
- [ ] `models/cost_tracking.py` — cost_tracking 表（client_id, cost_type, quantity, estimated_cost）

**批次 4 — Alembic 初始化+迁移:**
- [ ] 更新 `models/__init__.py` 导出全部 20 个模型
- [ ] 创建 `backend/alembic.ini` — 配置 async driver
- [ ] 创建 `backend/alembic/env.py` — async 模式，import Base.metadata
- [ ] 运行 `alembic revision --autogenerate -m "001_initial_schema"` 生成迁移
- [ ] 验证迁移脚本包含 `upgrade()` 和 `downgrade()` 两个函数
- [ ] 为关键字段添加索引（client_id, engine, keyword_id, created_at, event_type+status, share_links.token）

**批次 5 — PostgreSQL 触发器（Critic 审查加固）:**
- [ ] 在迁移脚本中创建 `set_updated_at()` 触发器函数：`CREATE FUNCTION set_updated_at() RETURNS TRIGGER AS $$ BEGIN NEW.updated_at = now(); RETURN NEW; END; $$ LANGUAGE plpgsql;`
- [ ] 为所有 20 张表创建 `BEFORE UPDATE` 触发器：`CREATE TRIGGER trigger_updated_at BEFORE UPDATE ON <table> FOR EACH ROW EXECUTE FUNCTION set_updated_at();`
- [ ] 确保 `jsonb_set()` 等原子 SQL 更新也能正确更新 `updated_at`

**批次 6 — PostgreSQL RLS 多租户防线（架构审查加固项 #1）:**
- [ ] 在初始迁移末尾追加 RLS 策略 SQL（~20 行）：
  - `ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;` — 对所有含 `client_id` 的业务表启用
  - `CREATE POLICY tenant_isolation ON <table> USING (client_id = current_setting('app.current_client_id')::uuid);`
  - 涉及的表：clients, keywords, collection_results, source_records, competitors, score_history, diagnostic_issues, optimization_tasks, generated_contents, content_citations, share_links, report_snapshots, cost_tracking
- [ ] RLS 与 session 工厂的集成已在 Step 2a `database.py` 中定义（`get_session()` 带 RLS，`get_service_session()` 给 Celery 用）
- [ ] admin 绕过 RLS 的实现方式：在 RLS 策略中添加条件 `USING (client_id = current_setting('app.current_client_id', true)::uuid OR current_setting('app.is_admin', true)::bool)`，避免需要多个数据库角色和连接池配置
  - `get_session()` 在 admin 请求时额外执行 `SET LOCAL app.is_admin = true`
  - `get_service_session(client_id=None)` 系统级操作时设置 `app.is_admin = true`
- [ ] 编写迁移测试：验证 RLS 策略生效（viewer 只能读到自己 client_id 的数据，admin 可读所有数据）

### 验证命令

```bash
cd geo-saas/backend
# 前置: 确保 .env 文件存在（Step 1 验证阶段已创建）
python -c "from app.models import Base; print(f'Tables: {len(Base.metadata.tables)}')"
# 预期: Tables: 20

# 验证迁移（需 Docker DB 运行，服务名 "db" 与 docker-compose.yml 一致）
docker compose -f ../docker-compose.yml up -d db && sleep 3
alembic upgrade head
alembic check
# 验证 downgrade 可执行
alembic downgrade base
alembic upgrade head
```

### 退出标准

- `Base.metadata.tables` 恰好 20 张表
- `alembic upgrade head` + `alembic downgrade base` 均无错误
- 所有 FK 约束正确
- 所有 JSONB 字段有 default
- 索引已创建
- **RLS 策略已启用**：viewer 连接只能读到自己 client_id 的数据（RLS 测试通过）

### 不变量

- 每张业务表都有 `id UUID PK` + `created_at TIMESTAMPTZ`
- 多租户表都有 `client_id UUID FK`

---

## Step 3: JWT 认证 + 多租户隔离

**模型层级**: default
**依赖**: Step 2b
**预计文件**: 8 个源文件 + 6 个测试文件
**回滚策略**: 删除 auth/ 目录、deps.py、schemas/auth.py，还原 main.py 到 Step 2b 完成时的状态（git checkout backend/app/main.py）

### 上下文摘要

实现 JWT 认证（登录/刷新 token）和多租户隔离（通过 `client_id` 过滤）。两种角色: admin（服务商，全部权限）和 viewer（客户，只读报告）。JWT payload 含 `user_id`, `role`, `client_ids`。本步骤会修改 `main.py` 以挂载 auth 路由，因此不可与 Step 4 并行。

### 任务清单

- [ ] 创建 `backend/app/schemas/auth.py` — `LoginRequest`, `TokenResponse`, `UserCreate`, `TokenPayload`
- [ ] 创建 `backend/app/auth/__init__.py`
- [ ] 创建 `backend/app/auth/jwt.py` — `create_access_token(user_id, role, client_ids)`, `decode_token(token)`, `create_refresh_token()`
  - **（架构审查加固项 #3）** access_token 过期时间 **30 分钟**（非默认的长时间），refresh_token 存 Redis（7 天过期），token 长度 **48 bytes**
  - `revoke_refresh_token(token)` — Redis DEL 实现即时吊销
  - `is_refresh_token_valid(token) -> bool` — Redis EXISTS 检查
- [ ] 创建 `backend/app/auth/routes.py` — `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`
- [ ] 创建 `backend/app/auth/middleware.py` — `get_current_user(token)` FastAPI 依赖
- [ ] 创建 `backend/app/deps.py` — `get_current_client_id(client_id, user)` 多租户校验, `require_admin(user)`
- [ ] **（架构审查加固项 #2）** 在 `main.py` 中添加:
  - `CORSMiddleware` — 配置允许的 origins（从 Settings 读取，生产环境白名单）
  - `slowapi` 限流中间件 — 全局默认 60 次/分钟，登录端点 5 次/分钟（防暴力破解）
  - share_link 访问端点 IP 限流 30 次/分钟
- [ ] 在 `main.py` 中挂载 auth 路由
- [ ] 创建 `backend/app/schemas/__init__.py`
- [ ] 编写测试基础设施（**全项目共用，后续步骤不再重复创建**）:
  - `backend/tests/__init__.py`
  - `backend/tests/conftest.py` — 详细实现:
    - **测试数据库**: 使用 `testcontainers[postgres]` 启动临时 PostgreSQL 容器（每次测试 session 一个），自动执行 `alembic upgrade head` 初始化 schema
    - **AsyncClient fixture**: `@pytest.fixture` 返回 `httpx.AsyncClient(app=app)`，配置 `base_url="http://test"`
    - **session fixture**: `@pytest.fixture` 返回测试用 `AsyncSession`，每个测试后自动回滚事务（事务隔离）
    - **认证 fixtures**: `admin_token`、`viewer_token`、`admin_headers`、`viewer_headers` — 预创建测试用户并生成 JWT
    - **数据工厂 fixtures**: `merchant_factory`、`client_factory`、`keyword_factory` — 使用 factory-boy 生成测试数据
    - **Redis fixture**: mock Redis（使用 `fakeredis[aioredis]`）用于 refresh token 和限流测试
  - `backend/tests/factories.py` — factory-boy 工厂类（MerchantFactory, ClientFactory, UserFactory, KeywordFactory）
  - `backend/tests/test_auth/__init__.py`
  - `backend/tests/test_auth/test_jwt.py` — 编解码、过期（30min）、无效 token、refresh token Redis 存取与吊销
  - `backend/tests/test_auth/test_routes.py` — 登录成功/失败、refresh、logout
  - `backend/tests/test_auth/test_tenant_isolation.py` — viewer 跨租户 403
  - `backend/tests/test_auth/test_rate_limit.py` — 验证登录端点限流（第 6 次请求返回 429）

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_auth/ -v
# 预期: 全部通过，无 FAIL
```

### 退出标准

- `POST /api/v1/auth/login` 正确用户返回 JWT（access 30min + refresh 7d）
- `POST /api/v1/auth/login` 错误密码返回 401
- admin token 可访问任意 client_id
- viewer token 访问非关联 client_id 返回 403
- access_token 过期后返回 401，可通过 refresh_token 换新
- `POST /api/v1/auth/logout` 成功吊销 refresh_token（Redis DEL）
- **CORS**: 非白名单 origin 请求被拒绝
- **限流**: 登录端点第 6 次请求返回 429 Too Many Requests
- 全部认证测试通过

---

## Step 4: 事件总线 + Celery 配置（原生 async）

**模型层级**: default
**依赖**: Step 3（串行，因 Step 3 已修改 main.py）
**预计文件**: 3 个源文件 + 1 个测试文件
**回滚策略**: 删除 events.py、events_registry.py、celery_app.py，还原 main.py 中事件相关挂载

### 上下文摘要

基于 PostgreSQL `events` 表 + Celery 实现轻量级事件总线。不用 Kafka（5-20 客户规模是过度设计）。事件发布写入 DB + 触发 Celery 任务异步处理。10 个核心事件类型驱动模块间协作。本步骤创建 `celery_app.py`，后续 Step 7/8 的 Celery 任务会追加到 autodiscover 列表。

**⚠️ 关键架构决策 — Celery 5.4+ 原生 async 支持（文档验证后更新）:**

经官方文档验证，Celery 5.4+ **原生支持 `async def` 任务**，不需要手动 `asyncio.run()` 包装。方案如下：

1. Celery 任务直接声明为 `async def`，框架自动管理事件循环
2. Worker 启动使用 `--pool gevent`（需安装 `celery[gevent]`），开发环境 Windows 下也可用 gevent
3. `EventBus` 统一使用 `async` 接口，Celery 任务中直接 `await emit()`
4. **不再需要** `async_helper.py` 和 `emit_sync()` — 消除同步/异步双接口的复杂度
5. docker-compose.yml 中 celery_worker 命令：`celery -A celery_app worker --pool gevent -c 20`

```python
# 示例：Celery 5.4+ 原生 async 任务
@app.task
async def collect_for_client(client_id: str):
    async with get_service_session(client_id) as session:
        # 直接 await async 操作
        await do_collection(session, client_id)
        await event_bus.emit("collection.completed", {"client_id": client_id})
```

### 任务清单

- [ ] 创建 `backend/app/events.py` — `EventBus` 类（统一 async 接口，Celery 5.4+ 原生 async 任务直接 await）:
  - `async emit(event_type, payload, session)` — 写入 events 表 + `process_event.delay(event_id)`，FastAPI 和 Celery 任务统一使用
  - `subscribe(event_type, handler)` — 注册处理器
  - `async process(event_id)` — 从 DB 读取事件，调用所有已注册 handler
  - 10 个核心事件类型常量
- [ ] 创建 `backend/celery_app.py` — Celery 实例 + Redis broker + Beat schedule（daily-collection 凌晨2点, weekly-reverse 周一4点, weekly-snapshot 周一6点）+ **动态 autodiscover**（`app.autodiscover_tasks(packages=["app.modules"])` 自动扫描所有 `modules/*/tasks.py`，无需手动追加列表）
  - **（架构审查加固项 #4）** docker-compose.yml 中 celery_beat 服务添加 `restart: always` + `healthcheck`（检测 Beat 进程存活）
  - 创建 `GET /admin/health` 端点（admin only）— 返回 Celery worker/beat 状态、Redis 连接、DB 连接、最近任务执行情况
- [ ] 创建 `backend/app/events_registry.py` — 全局事件订阅注册（各模块启动时调用）
- [ ] 编写测试:
  - `backend/tests/test_events.py` — emit→process→handler 被调用, 事件持久化到 DB, async Celery 任务正确触发

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_events.py -v
python -c "from celery_app import app; print(app.conf.beat_schedule)"
```

### 退出标准

- `EventBus.emit()` 写入 events 表且状态为 pending
- `EventBus.process()` 调用正确的 handler 且更新状态为 processed
- Celery Beat schedule 包含 3 个定时任务
- 事件处理失败时状态更新为 failed
- **celery_beat 容器** `restart: always` 且 healthcheck 配置正确
- **`GET /admin/health`** 返回各组件健康状态（需 admin 认证）

---

## Step 5: 共享服务层 (core/)

**模型层级**: default
**依赖**: Step 4（需要 Celery 用于 cost_controller 的异步告警，需要 events 表用于 quality_gate 的告警事件）
**预计文件**: 5 个源文件 + 4 个测试文件
**回滚策略**: 删除 core/ 目录。注意：如果 Step 6-8 已开始，需同时回滚这些依赖步骤。

### 上下文摘要

三个跨模块共享服务: LLM 客户端（OpenAI 兼容）、成本控制（每日限额，达限后通过 EventBus 发告警）、数据质量关卡（防止错误级联，剧变评分通过 EventBus 发告警），加上知识图谱读写服务（merchants.extra_info JSONB）。这些服务被所有业务模块依赖。依赖 Step 4 的原因：cost_controller 和 quality_gate 需要通过 EventBus 发送告警事件。

### 任务清单

- [ ] 创建 `backend/app/core/__init__.py`
- [ ] 创建 `backend/app/core/llm_client.py` — `LLMClient`:
  - `__init__(settings)` — 初始化 `openai.OpenAI(base_url, api_key)`
  - `chat(system, user, **kwargs) -> str` — 单轮对话
  - `chat_json(system, user, schema) -> dict` — JSON 模式
  - 自动记录 cost_tracking
- [ ] 创建 `backend/app/core/cost_controller.py` — `CostController`:
  - `check_limit(client_id, cost_type) -> bool`
  - `record_usage(client_id, cost_type, quantity) -> None`
  - 限额常量: LLM 50次/客户/天, Playwright 200次/客户/天
- [ ] 创建 `backend/app/core/quality_gate.py` — `DataQualityGate`:
  - `validate_collection(result) -> bool` — 采集结果质量检查
  - `validate_score_change(old, new) -> bool` — 评分剧变保护（>15分需人工确认）
  - `validate_task_generation(tasks) -> list` — 任务突发保护（>10个截断为5）
- [ ] 创建 `backend/app/core/knowledge_graph.py` — `KnowledgeGraphService`:
  - **（架构审查加固项 #5）** 所有 `extra_info` 写入操作必须通过 **Pydantic 模型验证**（定义 `MerchantExtraSchema` 限制允许的 key 和 value 类型），拒绝未知字段
  - `update_merchant_extra(merchant_id, key, value)` — 使用 **`jsonb_set()` 原子更新**（非 read-modify-write），避免并发覆盖
  - `get_merchant_extra(merchant_id, key) -> Any`
  - `merge_merchant_extra(merchant_id, data: dict)` — 使用 `||` 操作符原子合并，写入前 Pydantic 验证
- [ ] 编写测试:
  - `backend/tests/test_core/test_cost_controller.py`
  - `backend/tests/test_core/test_quality_gate.py`
  - `backend/tests/test_core/test_knowledge_graph.py`
  - （LLM 客户端测试用 mock，不实际调用 API）

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_core/ -v
```

### 退出标准

- CostController 达到限额后 check_limit 返回 False
- QualityGate 对短文本/剧变评分/任务突发正确拦截
- KnowledgeGraphService 能读写 merchants.extra_info（通过 `jsonb_set()` 原子更新）
- `MerchantExtraSchema` 拒绝未知字段（Pydantic ValidationError）
- 并发写入 extra_info 不丢数据（原子操作测试通过）
- LLM 客户端可初始化（mock 测试通过）

---

## Step 6: ① 采集器核心 — 适配器 + 提取器

**模型层级**: strongest（核心采集逻辑复杂度高）
**依赖**: Step 5
**预计文件**: 10 个新文件
**回滚策略**: 删除 modules/collector/ 目录

### 上下文摘要

AI 搜索采集器是数据采集层的核心。通过 Playwright 模拟用户在豆包/通义中搜索，抓取 AI 回答，提取品牌提及和引用来源。通义千问优先走 API（更稳定），豆包走 Playwright。双通道互为备份。

### 任务清单

- [ ] 创建 `backend/app/modules/__init__.py`
- [ ] 创建 `backend/app/modules/collector/__init__.py`
- [ ] 创建 `backend/app/modules/collector/base.py` — `SearchAdapter`(ABC) 抽象基类 + `RawSearchResult` + `MentionInfo` + `SourceRef` + `AdapterStatus` 数据类
- [ ] 创建 `backend/app/modules/collector/doubao.py` — `DoubaoAdapter(SearchAdapter)`:
  - `query(keyword, location)` — Playwright 打开豆包，输入查询，等待回答完成，截图
  - `parse(page)` — 解析 DOM 提取回答文本、引用来源
  - `health_check()` — 检查最近24h成功率
- [ ] 创建 `backend/app/modules/collector/tongyi.py` — `TongyiAdapter(SearchAdapter)`:
  - 优先 API 通道，Playwright 兜底
- [ ] 创建 `backend/app/modules/collector/dual_channel.py` — `DualChannelAdapter`:
  - `query()` — 先尝试 API，失败降级 Playwright
- [ ] 创建 `backend/app/modules/collector/session_manager.py` — `SessionManager`:
  - `get_authenticated_context(engine)` — 复用 cookie
  - `check_login_status(context)` — 检测登录态
  - `rotate_account()` — 账号轮转
- [ ] 创建 `backend/app/modules/collector/mention_extractor.py` — `MentionExtractor`:
  - `extract(text, merchant_names, competitor_names) -> list[MentionInfo]`
  - `_fuzzy_match(text, name)` — 处理简称/别名
- [ ] 创建 `backend/app/modules/collector/routes.py` — 4 个端点:
  - `POST /api/v1/collection/trigger`
  - `GET /api/v1/collection/status`
  - `GET /api/v1/collection/results/{client_id}`
  - `GET /api/v1/collection/health`
- [ ] 创建 `backend/app/modules/collector/service.py` — `CollectorService` 业务编排
- [ ] 创建 `backend/app/schemas/collector.py` — Pydantic 请求/响应模型（TriggerRequest, CollectionResultResponse, HealthResponse, StatusResponse）
- [ ] 编写测试:
  - `backend/tests/test_collector/test_mention_extractor.py` — 已知文本提取验证（至少5个测试用例）
  - `backend/tests/test_collector/test_routes.py` — 4 个 API 端点测试（含认证校验）
  - 注意: 不含端到端采集测试（不连接目标网站），仅验证逻辑正确性

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_collector/ -v
python -c "from app.modules.collector.base import SearchAdapter, RawSearchResult; print('✅')"
```

### 退出标准

- `MentionExtractor` 对含品牌名文本正确提取出 MentionInfo
- 4 个 API 端点可响应（含认证）
- `SearchAdapter` 接口完整（query/parse/health_check）
- 所有采集器测试通过

---

## Step 7: ① 采集策略 + 调度 + 降级

**模型层级**: default
**依赖**: Step 6
**可与 Step 8 并行**: ✅
**预计文件**: 7 个新文件
**回滚策略**: 删除新增的策略文件

### 上下文摘要

采集不是"全部跑一遍"，而是有策略的：T1交易意图词每日采集，T3信息词每3天；分布式时间调度避免集中请求；五级降级保证可用性；DOM 指纹检测引擎页面变化。Playwright 并发 Semaphore=4。

### 任务清单

- [ ] 创建 `backend/app/modules/collector/strategy.py` — 分层采集频率:
  - `COLLECTION_TIERS` — T1 daily, T2 daily, T3 every_3_days
  - `should_collect(keyword, history) -> bool` — 基于稳定性决定
  - `get_collection_frequency(keyword) -> str`
- [ ] 创建 `backend/app/modules/collector/scheduler.py` — 分布式调度:
  - `distribute_collection_times(keywords) -> Schedule` — 分散到 6:00-23:00
  - `enforce_min_interval(keywords, min_gap=5)` — 同引擎≥5分钟间隔
  - `_semaphore = asyncio.Semaphore(4)` — 并发限制
- [ ] 创建 `backend/app/modules/collector/degradation.py` — 五级降级:
  - `DegradationManager` — Level 0-4 (正常/降频/代理IP/切换账号/人工介入)
  - `get_current_level(engine)`, `escalate()`, `deescalate()`
- [ ] 创建 `backend/app/modules/collector/location.py` — 位置模拟:
  - `LocationManager` — 获取客户坐标 + 目标客群区域（最多4个）
  - `should_use_multi_location(keyword)` — 只有地域相关词需要
- [ ] 创建 `backend/app/modules/collector/format_detector.py` — DOM 变化检测:
  - `FormatChangeDetector` — 指纹计算 + 与历史对比 + 触发告警
- [ ] 创建 `backend/app/modules/collector/sla.py` — 采集 SLA:
  - `CollectionSLA` — healthy(>95%) / degraded(80-95%) / critical(50-80%) / offline(<20%)
- [ ] 创建 `backend/app/modules/collector/tasks.py` — Celery 任务:
  - `collect_for_client(client_id)` — 客户级入口
  - `collect_single_keyword(client_id, keyword_id, engine)` — 单词单引擎
  - `run_daily_pipeline()` — Beat 入口
- [ ] 编写测试:
  - `backend/tests/test_collector/test_strategy.py`
  - `backend/tests/test_collector/test_degradation.py`
  - `backend/tests/test_collector/test_format_detector.py`
  - `backend/tests/test_collector/test_sla.py`

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_collector/ -v --cov=app.modules.collector --cov-report=term-missing
```

### 退出标准

- T3 稳定词被正确降频
- 降级策略按成功率正确升/降级
- DOM 指纹变化检测触发告警事件
- SLA 阈值判定正确
- Celery 任务可注册和调度
- 覆盖率 ≥ 80%

---

## Step 8: ② 信源采集与分析（3 个 Must Have 平台）

**模型层级**: default
**依赖**: Step 5
**可与 Step 7 并行**: ✅
**预计文件**: 10 个新文件
**回滚策略**: 删除 modules/source_analyzer/ 目录

### 上下文摘要

信源分析采集商户在百度地图、大众点评、百度百科 3 个 Must Have 平台的公开信息，检测字段级一致性和变化。其余 3 个平台（美团/小红书/知乎）推迟到 Phase 4。字段一致性对比含模糊匹配（电话格式差异）和 LLM 语义匹配（地址表述差异）。

### 任务清单

- [ ] 创建 `backend/app/modules/source_analyzer/__init__.py`
- [ ] 创建 `backend/app/modules/source_analyzer/base.py` — `PlatformScraper`(ABC) + `PLATFORMS` 配置
- [ ] 创建 `backend/app/modules/source_analyzer/scrapers/__init__.py`
- [ ] 创建 `backend/app/modules/source_analyzer/scrapers/baidu_map.py` — 百度地图采集（name/address/phone/hours/photos/rating）
- [ ] 创建 `backend/app/modules/source_analyzer/scrapers/dianping.py` — 大众点评采集（name/address/phone/hours/price/rating/reviews）
- [ ] 创建 `backend/app/modules/source_analyzer/scrapers/baidu_baike.py` — 百度百科采集（entry_exists/content_quality/references）
- [ ] 创建 `backend/app/modules/source_analyzer/consistency.py` — `ConsistencyChecker`:
  - `compare_field(field, values, ground_truth) -> ConsistencyResult`
  - `fuzzy_match(a, b) -> float` — SequenceMatcher
  - `semantic_match(a, b) -> float` — LLM 调用（地址等复杂字段）
  - `get_overall_consistency(client_id) -> float`
- [ ] 创建 `backend/app/modules/source_analyzer/change_detector.py` — `SourceChangeDetector`:
  - `detect(client_id, platform) -> list[FieldChange]`
  - `classify_change(old, new) -> str` — 变化类型分类
- [ ] 创建 `backend/app/modules/source_analyzer/service.py` — `SourceAnalyzerService` 业务编排
- [ ] 创建 `backend/app/modules/source_analyzer/tasks.py` — Celery 任务
- [ ] 创建 `backend/app/modules/source_analyzer/routes.py` — 4 个端点:
  - `GET /api/v1/sources/{client_id}/overview`
  - `GET /api/v1/sources/{client_id}/consistency`
  - `GET /api/v1/sources/{client_id}/changes`
  - `POST /api/v1/sources/{client_id}/refresh`
- [ ] 创建 `backend/app/schemas/source.py` — Pydantic 请求/响应模型
- [ ] 编写测试:
  - `backend/tests/test_source_analyzer/test_consistency.py` — 一致/minor_diff/wrong/missing
  - `backend/tests/test_source_analyzer/test_change_detector.py`
  - `backend/tests/test_source_analyzer/test_routes.py`

### 验证命令

```bash
cd geo-saas/backend
pytest tests/test_source_analyzer/ -v --cov=app.modules.source_analyzer --cov-report=term-missing
```

### 退出标准

- 3 个平台采集器实现完整（baidu_map/dianping/baidu_baike）
- 字段一致性对比正确（"010-12345678" vs "01012345678" → minor_diff）
- 变化检测识别字段值变更
- 4 个 API 端点可响应
- 覆盖率 ≥ 80%

---

## 全局不变量（每步完成后验证）

1. `alembic check` 无 pending 迁移
2. `pytest` 全部通过（0 failures）
3. 无硬编码密钥（grep -r "sk-" "password=" 等）
4. 所有 API 端点需认证（无 public 端点，health 除外）
5. 多租户隔离: viewer 不可跨 client_id 访问
6. **RLS 生效**: 业务表均启用 Row Level Security（Step 2b 后）
7. **CORS + 限流**: 所有端点受 CORS 白名单和 slowapi 限流保护（Step 3 后）
8. **JSONB 写入**: 所有 extra_info 更新走原子操作 + Pydantic 验证（Step 5 后）

---

## 并行执行总结

| 步骤 | 依赖 | 串行/并行 | 修改共享文件 |
|------|------|-----------|-------------|
| Step 1 | 无 | 串行 | — |
| Step 2a | Step 1 | 串行 | — |
| Step 2b | Step 2a | 串行 | — |
| Step 3 | Step 2b | 串行 | main.py（挂载 auth 路由） |
| Step 4 | Step 3 | 串行 | main.py（挂载事件处理）+ celery_app.py（创建） |
| Step 5 | Step 4 | 串行 | — |
| Step 6 | Step 5 | 串行 | — |
| Step 7 | Step 6 | **可与 Step 8 并行** | 无（autodiscover 自动扫描） |
| Step 8 | Step 5 | **可与 Step 7 并行** | 无（autodiscover 自动扫描） |

**关键路径**: 1 → 2a → 2b → 3 → 4 → 5 → 6 → 7
**最大并行度**: 2（Step 7 + Step 8）
**并行冲突管理**: `celery_app.py` 使用动态 autodiscover 扫描 `app.modules/*/tasks.py`，Step 7/8 各自创建 `tasks.py` 即可被发现，**无需修改任何共享文件**，彻底消除并行冲突。
