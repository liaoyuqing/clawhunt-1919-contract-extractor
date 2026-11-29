"""对接点：把规则抽取器挂进文档自动化服务的 FastAPI 路由（接口桩）。

本单只交付抽取器本身，路由是**接口桩**，用于说明集成方式：

* 上游（本合同解析工单）产出结构化文本，形状为 ``{"pages": [...]}``；
* 本模块把结果转成统一响应体 ``{"fields": {...}, "meta": {...}}``，
  作为文档自动化结果的 ``extract`` 段落返回；
* 下游（置信度计算、人工核对台）只读 ``fields`` 与 ``meta``，不感知规则细节。

FastAPI 不是本仓库的测试依赖，因此导入失败时本模块退化为纯函数，
不会影响 ``pytest`` 与规则本身的可用性。
"""
from __future__ import annotations

import sys
import pathlib
from typing import Any, Dict

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extractor import rule_extract_basic  # noqa: E402

API_VERSION = "1.0"


def build_response(payload: Dict[str, Any], limit: int = 3) -> Dict[str, Any]:
    """把一次抽取包装成服务响应体（无副作用的纯函数）。"""
    result = rule_extract_basic(payload.get("structure", payload), limit=limit)
    return {
        "api_version": API_VERSION,
        "fields": {
            "contract_no": result["contract_no"],
            "sign_date": result["sign_date"],
            "service_start": result["service_start"],
            "service_end": result["service_end"],
        },
        "meta": result["meta"],
        "needs_review": any(
            bool(result[name]) and any(item.get("conflict") for item in result[name])
            for name in ("contract_no", "sign_date", "service_start", "service_end")
        ),
    }


try:  # pragma: no cover - 取决于环境是否装了 FastAPI
    from fastapi import APIRouter, Body

    router = APIRouter(prefix="/internal/doc-automation", tags=["doc-automation"])

    @router.post("/contract/extract-basic")
    def extract_basic(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
        """POST 一份结构化合同文本，返回四字段候选列表。"""
        return build_response(payload)

except Exception:  # pragma: no cover
    router = None
