"""FastAPI 适配层冒烟：真起服务、真发 HTTP 请求，验证路由契约。

只在装了 fastapi + httpx 的环境里跑（pip install -r requirements-api.txt）；
4 条验收标准不依赖本脚本。运行后重写 docs/checks/api-smoke.log。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.fastapi_adapter import create_app  # noqa: E402
from integration.stub_router import ROUTE_CONTRACT  # noqa: E402

OUT = ROOT / "docs" / "checks" / "api-smoke.log"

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


def main() -> int:
    from fastapi.testclient import TestClient

    client = TestClient(create_app())
    response = client.post(ROUTE_CONTRACT["path"], json=PAYLOAD)
    body = response.json()
    fields = body["fields"]
    lines = [
        "fastapi adapter smoke (TestClient, real HTTP route)",
        "--------",
        "path: " + ROUTE_CONTRACT["path"],
        "status_code: " + str(response.status_code),
        "contract_no: " + json.dumps(fields["contract_no"][0]["value"], ensure_ascii=False),
        "sign_date: " + json.dumps(fields["sign_date"][0]["value"], ensure_ascii=False),
        "service_start: " + json.dumps(fields["service_start"][0]["value"], ensure_ascii=False),
        "service_end: " + json.dumps(fields["service_end"][0]["value"], ensure_ascii=False),
        "end_date_derived: " + str(fields["service_end"][0]["end_date_derived"]),
        "needs_review: " + str(body["needs_review"]),
    ]
    ok = (
        response.status_code == 200
        and fields["contract_no"][0]["value"] == "HT-2026-0311"
        and fields["sign_date"][0]["value"] == "2026-03-01"
        and fields["service_start"][0]["value"] == "2026-03-01"
        and fields["service_end"][0]["value"] == "2027-02-28"
        and fields["service_end"][0]["end_date_derived"] is True
    )
    lines += ["", "verdict: " + ("PASS" if ok else "FAIL"), "exit_code: " + ("0" if ok else "1")]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
