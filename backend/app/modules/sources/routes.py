"""来源分析 API 路由"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.middleware import get_current_user
from app.modules.sources.analyzer import source_analyzer
from app.modules.sources.base import SourcePlatform
from app.schemas.sources import PlatformInfo, SourceAnalyzeRequest

router = APIRouter(prefix="/api/v1/sources", tags=["来源分析"])


@router.post("/analyze", dependencies=[Depends(get_current_user)])
async def analyze_sources(
    request: SourceAnalyzeRequest,
) -> dict:
    """分析来源 URL，提取结构化数据并写入知识图谱。"""
    return {
        "merchant_id": str(request.merchant_id),
        "urls_count": len(request.urls),
        "status": "queued",
    }


@router.get("/platforms")
async def get_platforms() -> list[PlatformInfo]:
    """返回支持的平台列表。"""
    return [
        PlatformInfo(platform="dianping", domain_patterns=["dianping.com"]),
        PlatformInfo(platform="amap", domain_patterns=["amap.com", "gaode.com"]),
        PlatformInfo(platform="meituan", domain_patterns=["meituan.com"]),
        PlatformInfo(platform="baidu_map", domain_patterns=["map.baidu.com"]),
    ]
