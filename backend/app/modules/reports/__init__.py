"""
报告模块 — 周报快照生成与 PDF 导出

主要组件：
- aggregator: 聚合客户周维度数据
- service: 创建快照、渲染 HTML/PDF
- routes: FastAPI 路由
- tasks: Celery 异步任务
"""

from __future__ import annotations
