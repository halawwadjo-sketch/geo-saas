"""
模型包统一导出

导出 Base、全部 20 个 ORM 模型类及所有枚举类型，
使其他模块可通过 `from app.models import ...` 直接导入。
"""

# ─── 基类 ────────────────────────────────────────────────────────────────────
from app.models.base import Base, TimestampMixin

# ─── 核心实体（Step 2a） ────────────────────────────────────────────────────
from app.models.merchant import Merchant
from app.models.merchant_relation import MerchantRelation, RelationType
from app.models.client import Client, ClientMode, OnboardingStatus
from app.models.user import User, UserRole
from app.models.keyword import Keyword, IntentTier, KeywordStatus

# ─── 数据采集（Step 2b 批次 1） ──────────────────────────────────────────────
from app.models.collection_result import CollectionResult
from app.models.source_record import SourceRecord, ConsistencyStatus
from app.models.reverse_model import ReverseModel
from app.models.competitor import Competitor

# ─── 评分+任务（Step 2b 批次 2） ──────────────────────────────────────────────
from app.models.score_history import ScoreHistory
from app.models.diagnostic_issue import DiagnosticIssue, IssueSeverity, IssueStatus
from app.models.optimization_task import OptimizationTask, TaskPriority, TaskStatus
from app.models.generated_content import GeneratedContent, ContentStatus

# ─── 报告+系统（Step 2b 批次 3） ──────────────────────────────────────────────
from app.models.content_citation import ContentCitation
from app.models.share_link import ShareLink
from app.models.report_snapshot import ReportSnapshot
from app.models.report_access_log import ReportAccessLog
from app.models.audit_log import AuditLog
from app.models.event import Event, EventStatus
from app.models.cost_tracking import CostTracking
from app.models.system_config import SystemConfig

__all__ = [
    # 基类
    "Base",
    "TimestampMixin",
    # 核心实体
    "Merchant",
    "MerchantRelation",
    "RelationType",
    "Client",
    "ClientMode",
    "OnboardingStatus",
    "User",
    "UserRole",
    "Keyword",
    "IntentTier",
    "KeywordStatus",
    # 数据采集
    "CollectionResult",
    "SourceRecord",
    "ConsistencyStatus",
    "ReverseModel",
    "Competitor",
    # 评分+任务
    "ScoreHistory",
    "DiagnosticIssue",
    "IssueSeverity",
    "IssueStatus",
    "OptimizationTask",
    "TaskPriority",
    "TaskStatus",
    "GeneratedContent",
    "ContentStatus",
    # 报告+系统
    "ContentCitation",
    "ShareLink",
    "ReportSnapshot",
    "ReportAccessLog",
    "AuditLog",
    "Event",
    "EventStatus",
    "CostTracking",
    "SystemConfig",
]
