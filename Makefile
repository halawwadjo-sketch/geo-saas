# ═══════════════════════════════════════════════════════════════════════════════
# GEO SaaS — 常用操作一键命令
# 用法：在项目根目录 `make <target>`
# Windows 用户推荐在 Git Bash / WSL / PowerShell 里用 `make`（或直接抄命令跑）
# ═══════════════════════════════════════════════════════════════════════════════

.PHONY: help up down restart logs ps migrate seed reset test-backend shell-db

help:  ## 显示所有可用命令
	@echo ""
	@echo "GEO SaaS 常用命令："
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'
	@echo ""

up:  ## 启动全部服务 + 迁移 + 种子数据（首次用这个）
	@[ -f .env ] || cp .env.example .env
	docker-compose up -d
	@echo "⏳ 等待 Postgres 就绪..."
	@until docker-compose exec -T postgres pg_isready -U geo_user >/dev/null 2>&1; do sleep 2; done
	docker-compose exec -T backend alembic upgrade head
	docker-compose exec -T backend python -m scripts.seed_demo
	@echo ""
	@echo "✅ 就绪！打开 http://localhost:5173 —— 账号 admin / admin123"
	@echo ""

down:  ## 停止所有服务（保留数据卷）
	docker-compose down

reset:  ## 停止并清空数据库 / Redis 卷（完全重来）
	docker-compose down -v
	@echo "✅ 已清理。跑 'make up' 重新初始化。"

restart:  ## 重启后端服务（改代码后常用）
	docker-compose restart backend celery_worker celery_beat

logs:  ## 跟看后端日志
	docker-compose logs -f backend

logs-frontend:  ## 跟看前端日志
	docker-compose logs -f frontend

ps:  ## 查看所有容器状态
	docker-compose ps

migrate:  ## 执行数据库迁移（改模型后用）
	docker-compose exec backend alembic upgrade head

seed:  ## 重新写入种子数据（需先 reset 清库，否则跳过）
	docker-compose exec backend python -m scripts.seed_demo

test-backend:  ## 跑后端单元测试
	docker-compose exec backend pytest --no-cov -q

shell-db:  ## 进 Postgres psql
	docker-compose exec postgres psql -U geo_user -d geo_saas

shell-backend:  ## 进后端容器 bash
	docker-compose exec backend bash
