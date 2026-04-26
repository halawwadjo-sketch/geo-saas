## 动机

<!-- 这个改动解决什么问题 / 实现什么需求，贴 issue 链接 -->
<!-- 例：closes #42 -->

## 方案

<!-- 关键设计决策 1-3 条，为什么这么做而不是那么做 -->

## 改动清单

- 新增
- 修改
- 删除

## 测试

- [ ] 单元测试：
- [ ] 手动验证：在 Dashboard / API 上点了 ，结果符合预期

## 截图（UI 改动必须）

<!-- before / after 对比图 -->

## 风险与回滚

<!-- 有没有数据库破坏性变更 / 需要同步部署什么 / 回滚方式 -->

---

## 提交前自查

- [ ] 分支从最新 master 起，已解决冲突
- [ ] 提交消息符合格式（`feat: / fix: / refactor:` 等）
- [ ] `make test-backend` 全绿 / CI backend-test 通过
- [ ] 前端改动：`npm run type-check && npm run build` 通过
- [ ] 新增/修改了 API → OpenAPI (`/docs`) 能正常渲染
- [ ] 改了数据模型 → 生成了对应 Alembic 迁移
- [ ] 没有 `console.log` / `print` 调试语句残留
- [ ] 没有硬编码凭证
- [ ] README / 其他文档是否需要同步更新
