"""FastAPI 适配层测试：核心模块不依赖 Web 框架，但项目统一技术约定是 FastAPI，

因此另给一层薄壳 app/fastapi_adapter.py。这里真起路由、真发请求验证契约；
没装 fastapi 时整组跳过（核心 4 条验收标准不受影响）。
"""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi", reason="未安装 fastapi，跳过适配层测试（核心用例不需要）")

from fastapi.testclient import TestClient  # noqa: E402

from app.fastapi_adapter import create_app  # noqa: E402
from integration.stub_router import ROUTE_CONTRACT  # noqa: E402

PAYLOAD = {
    "pages": [
        {
            "page_no": 1,
            "blocks": [
                {"type": "text", "text": "合同编号：HT-2026-0311"},
                {"type": "text", "text": "签订日期：2026年3月1日"},
                {"type": "text", "text": "服务期：为期 12 个月，自 2026年3月1日起"},
            ],
        }
    ]
}


def test_route_path_matches_contract():
    paths = {route.path for route in create_app().routes}
    assert ROUTE_CONTRACT["path"] in paths


def test_post_returns_four_fields():
    response = TestClient(create_app()).post(ROUTE_CONTRACT["path"], json=PAYLOAD)
    assert response.status_code == 200
    body = response.json()
    assert set(body["fields"]) == {"contract_no", "sign_date", "service_start", "service_end"}
    assert body["fields"]["contract_no"][0]["value"] == "HT-2026-0311"
    assert body["fields"]["sign_date"][0]["value"] == "2026-03-01"
    assert body["fields"]["service_start"][0]["value"] == "2026-03-01"
    assert body["fields"]["service_end"][0]["value"] == "2027-02-28"
    assert body["fields"]["service_end"][0]["end_date_derived"] is True


def test_empty_document_returns_400():
    """空文档是调用方错误：回 400 并说明原因，而不是 500 或静默空结果。"""
    response = TestClient(create_app()).post(ROUTE_CONTRACT["path"], json={"pages": []})
    assert response.status_code == 400
    assert "没有可用文本" in response.json()["detail"]
