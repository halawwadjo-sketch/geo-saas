# 贡献指南

欢迎一起开发 GEO SaaS！这份文档把"从零到提交第一个 PR"要知道的事讲清楚。

---

## 一、五分钟搭好本地环境

只需装 **Docker Desktop**（Windows/macOS）或 Docker Engine（Linux）。Python / Node 都**不用**本机装。

```bash
git clone https://github.com/halawwadjo-sketch/geo-saas.git
cd geo-saas
cp .env.example .env      # Windows PowerShell: Copy-Item .env.example .env
make up                   # 起 6 个容器 + 迁移 + 种子数据
```

打开 http://localhost:5173，用 `admin / admin123` 登录即可。

看 [README.md](./README.md) 了解完整功能矩阵和命令清单。

---

## 二、日常开发工作流

### 分支策略

- `master` —— 可发布分支，受保护，只接受 PR 合入
- `feat/<短描述>` —— 新功能，如 `feat/keyword-bulk-import`
- `fix/<短描述>` —— Bug 修复，如 `fix/login-jwt-refresh`
- `refactor/<短描述>` —— 重构
- `docs/<短描述>` —— 纯文档改动

**建议工作流：** 拉 master → 开新分支 → 在分支上提交 → 开 PR → review 通过 → squash 合入。

```bash
git checkout master && git pull
git checkout -b feat/my-new-thing
# ... 改代码、写测试、跑测试 ...
git push -u origin feat/my-new-thing
# 去 GitHub 上开 PR
```

### 提交消息格式

follow 现有仓库风格（看 `git log --oneline` 就知道）：

```
<类型>: <简短描述 — 中文优先>

<可选正文，说清楚"为什么"改而非"改了什么">
```

类型：`feat` / `fix` / `refactor` / `docs` / `test` / `chore` / `perf` / `ci`

好例子：
```
feat: 关键词批量导入 — 支持 CSV 拖拽上传
fix: 登录端点 500 — LoginRequest 被 FastAPI 错认成 Query
refactor: 抽出 _pwd_context 替代 passlib（绕开 bcrypt 5.x 兼容）
```

不要出现：`update xxx`、`fix bug`、`misc` 这种没信息量的消息。

---

## 三、代码规范

### 通用

- **注释、commit、任务列表全部用中文**；代码标识符保留英文。
- 函数 ≤ 50 行、文件 ≤ 800 行；嵌套 ≤ 4 层。
- 不可变优先：对象更新 → 返回新副本，别 in-place mutate。
- 所有错误显式处理；不许静默吞异常。
- **不许硬编码密钥、API key、连接串到代码里**，都走环境变量 + `.env`。

### 后端（Python 3.12 + FastAPI + SQLAlchemy 2.0）

- 全部用 `async def`；数据库操作走 `AsyncSession`。
- Pydantic v2 schema 放 `backend/app/schemas/`，ORM 模型放 `backend/app/models/`。
- 新功能模块放 `backend/app/modules/<name>/`，包含 `routes.py / service.py / __init__.py`。
- 凡涉及租户数据的查询必须考虑 RLS（`SET app.current_client_id`），参考 `app/database.py` 里的 `get_session` / `get_service_session`。
- **不要**在路由文件顶部写 `from __future__ import annotations` —— 会让 FastAPI 把 Pydantic body 误识别为 Query。

### 前端（Vue 3 + TS + Pinia + Tailwind）

- Composition API + `<script setup lang="ts">`，不用 Options API。
- 跨页状态 → Pinia store（`src/stores/`）；局部状态 → `ref`/`reactive`。
- 所有 HTTP 调用走 `src/api/*.ts` 封装，不在组件里直接 `axios.get`。
- 路径别名 `@/` 指向 `src/`；相对路径 `../../` 最多一层。
- Tailwind 优先，避免写 inline style；组件自定义 class 放 `<style scoped>`。

---

## 四、测试要求

### 后端

```bash
make test-backend                              # 全部跑
docker-compose exec backend pytest tests/test_scoring -q    # 单模块
```

- **新功能必须带单元测试**；bug 修复先写一个失败的测试再改代码（TDD）。
- 测试文件放 `backend/tests/test_<module>/`，命名 `test_*.py`。
- 目标覆盖率 80%+（核心业务模块 90%+）。
- 数据库依赖测试用 `testcontainers[postgres]`（conftest 已就绪）。

### 前端

```bash
cd frontend && npm run type-check    # vue-tsc 类型检查（CI 会跑）
npm run build                         # 生产构建必须通过
```

前端单元测试暂未启用，如果你加 Vitest 配置，PR 欢迎。

---

## 五、提交 PR 的 Checklist

开 PR 前请自己过一遍：

- [ ] 分支从最新 master 起，已解决冲突
- [ ] 提交消息符合格式
- [ ] `make test-backend` 全绿
- [ ] 前端改动：`npm run type-check && npm run build` 通过
- [ ] 新增/修改了 API → OpenAPI (`/docs`) 能正常渲染
- [ ] 改了数据模型 → 生成了对应 Alembic 迁移（`alembic revision --autogenerate -m "xxx"`）
- [ ] 没有 console.log / print 调试语句残留
- [ ] 没有硬编码凭证
- [ ] README / 其他文档是否需要同步更新

### PR 描述模板

```markdown
## 动机
<这个改动解决什么问题 / 实现什么需求，贴 issue 链接>

## 方案
<关键设计决策 1-3 条，为什么这么做而不是那么做>

## 改动清单
- 新增 xxx
- 修改 xxx
- 删除 xxx

## 测试
- [ ] 单元测试：xxx
- [ ] 手动验证：在 Dashboard / API 上点了 xxx，结果符合预期

## 截图（UI 改动必须）
<before / after>

## 风险与回滚
<有没有数据库破坏性变更 / 需要同步部署什么 / 回滚方式>
```

---

## 六、数据库迁移

改了 `backend/app/models/` 下的模型 → 一定要生成迁移：

```bash
docker-compose exec backend alembic revision --autogenerate -m "描述变更"
docker-compose exec backend alembic upgrade head
```

- Alembic 生成的迁移文件**要人工 review**，autogenerate 经常漏索引和枚举。
- ENUM 类型改动：参考 `001_initial_schema.py` 里的 `_enum()` helper，用 `postgresql.ENUM` 而非 `sa.Enum`（后者会静默忽略 `create_type=False`）。
- 破坏性变更（删列 / 改类型）必须写**可回滚的 downgrade**。

---

## 七、常见坑（踩过的别再踩）

| 症状 | 原因 | 解法 |
|---|---|---|
| `/api/v1/auth/login` 返回 500 | `from __future__ import annotations` 让 FastAPI 把 Pydantic body 识别为 Query | 删掉那行 import |
| `password cannot be longer than 72 bytes` | passlib 1.7.4 不兼容 bcrypt 5.x | 直接用 `bcrypt.hashpw/checkpw`，别用 `CryptContext` |
| 迁移报 `type "xxx_enum" already exists` | `sa.Enum(create_type=False)` 被 SA 忽略 | 改用 `postgresql.ENUM` |
| 前端白屏，console 报 `Failed to load /src/main.ts` | 缺入口文件 | 看 `frontend/src/main.ts` 是否存在 |
| docker push 报 schannel SSL 错 | Windows Git 默认 schannel 握手不稳 | `git config --local http.sslBackend openssl` |
| `make up` 里 alembic 报找不到 `app` 包 | PYTHONPATH 没注入 | `backend/alembic/env.py` 已处理；本地跑记得 `cd backend` |

---

## 八、问题咨询

- **开发问题**：开 GitHub Issue，贴报错、复现步骤、`docker-compose logs`
- **设计决策**：发 Discussion 或直接联系维护者
- **紧急 bug**：开 Issue 时打 `label: critical`

---

## License

当前处于内部开发阶段，贡献默认遵循仓库统一授权（待定）。首次贡献时 reviewer 会提醒你签 CLA（如果后续引入）。

感谢贡献 🎉
