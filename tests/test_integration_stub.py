"""对接点冒烟：接口桩的响应体形状与 needs_review 标记。"""
from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integration import stub_router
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


def test_route_contract_is_text_only():
    """路由契约是纯文本，本模块不 import 任何 Web 框架。"""
    from integration import stub_router

    assert stub_router.ROUTE_CONTRACT["method"] == "POST"
    assert stub_router.ROUTE_CONTRACT["path"].endswith("/contract/extract-basic")
    assert not hasattr(stub_router, "router")
    source = pathlib.Path(stub_router.__file__).read_text(encoding="utf-8")
    imports = [line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "from "))]
    third_party = [line for line in imports if not line.split()[1].startswith(("__future__", "sys", "pathlib", "typing", "extractor", "."))]
    assert third_party == [], third_party


def test_handle_matches_build_response():
    payload = {"structure": "合同编号：HANDLE-2026-01  签订日期：2026 年 3 月 1 日"}
    assert stub_router.handle(payload) == stub_router.build_response(payload)
