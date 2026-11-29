"""对接点：把规则抽取器接进文档自动化服务（接口桩）。

本单只交付抽取器本身，**不交付 Web 框架**，因此这里给出的是纯函数契约：

* 上游（本合同解析工单）产出结构化文本，形状为 ``{"pages": [...]}``；
* ``build_response(payload)`` 把它转成统一响应体 ``fields`` + ``meta`` + ``needs_review``；
* ``ROUTE_CONTRACT`` 用文本描述路由（方法 / 路径 / 请求体 / 响应体），
  接入方按它自己注册，本模块不 import 任何第三方 Web 包。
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


# 路由只作为**文本契约**给出，本模块不 import 任何 Web 框架：
# 一旦这里 import 任何 Web 框架，仓库就多出一个「装了才生效」的隐藏依赖，
# 与「运行期零第三方依赖」的承诺冲突。接入方按下述契约自行注册路由。
ROUTE_CONTRACT = {
    "method": "POST",
    "path": "/internal/doc-automation/contract/extract-basic",
    "request_body": {"structure": "<任意结构化合同文本，见 normalize.py>"},
    "response_body": "{api_version, fields, meta, needs_review}",
}


def handle(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Web 层唯一需要调用的函数：入参是请求体，出参就是响应体。"""
    return build_response(payload)
