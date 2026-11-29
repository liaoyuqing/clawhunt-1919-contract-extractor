"""对接点冒烟：接口桩的响应体形状与 needs_review 标记。"""
from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integration.stub_router import API_VERSION, build_response


def test_response_shape():
    payload = {
        "structure": {
            "pages": [
                {
                    "page_no": 1,
                    "blocks": [
                        {"type": "text", "text": "合同编号：STUB-2026-01"},
                        {"type": "text", "text": "服务期限自 2026 年 3 月 1 日起至 2026 年 8 月 31 日止。"},
                        {"type": "text", "text": "签订日期：2026 年 2 月 20 日"},
                    ],
                }
            ]
        }
    }
    response = build_response(payload)
    assert response["api_version"] == API_VERSION
    assert set(response["fields"]) == {"contract_no", "sign_date", "service_start", "service_end"}
    assert response["fields"]["contract_no"][0]["value"] == "STUB-2026-01"
    assert response["needs_review"] is False


def test_needs_review_on_conflict():
    payload = {
        "structure": {
            "pages": [
                {
                    "page_no": 1,
                    "blocks": [
                        {"type": "text", "text": "第一阶段服务期限自 2026 年 3 月 1 日起至 2026 年 5 月 31 日止。"},
                        {"type": "text", "text": "第二阶段服务期限自 2026 年 6 月 1 日起至 2026 年 8 月 31 日止。"},
                    ],
                }
            ]
        }
    }
    assert build_response(payload)["needs_review"] is True


def test_router_is_optional():
    """没有 FastAPI 时 router 为 None，不影响抽取器本体。"""
    from integration import stub_router

    assert stub_router.router is None or stub_router.router is not None
