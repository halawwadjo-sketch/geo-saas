# ═══════════════════════════════════════════════════════════════════════════════
# GEO SaaS 后端 Dockerfile
# 基础镜像：Python 3.12 slim（体积小，安全补丁快）
# ═══════════════════════════════════════════════════════════════════════════════

FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 防止 Python 生成 .pyc 文件，确保输出实时刷新
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # pip 配置：禁用缓存，减小镜像体积
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 安装系统依赖：
#   - curl：用于健康检查
#   - 其他依赖由 playwright install --with-deps 负责安装
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    # weasyprint 运行时依赖（Cairo + Pango + GDK-PixBuf + CJK 字体）
    libcairo2 \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*

# 先复制依赖文件，利用 Docker 层缓存
# 仅当 requirements.txt 变更时才重新安装依赖
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# 安装 Playwright 及 Chromium 浏览器 + 系统依赖
# --with-deps 自动安装 Chromium 所需的所有系统库
RUN playwright install --with-deps chromium

# 复制应用代码（放在最后，避免代码变更导致重新安装依赖）
COPY . .

# 暴露 FastAPI 端口
EXPOSE 8000

# 默认启动命令（docker-compose 中会覆盖此命令）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
