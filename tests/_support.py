"""测试共用的小工具：夹具加载与候选取值。"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "cases.json"
FIELDS = ("contract_no", "sign_date", "service_start", "service_end")
REQUIRED_KEYS = ("value", "score", "char_start", "char_end")


def load_cases() -> List[Dict[str, Any]]:
    with FIXTURES.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload["cases"]


def case_ids() -> List[str]:
    return [case["id"] for case in load_cases()]


def top(result: Dict[str, Any], field: str) -> Any:
    items = result.get(field) or []
    return items[0]["value"] if items else None


def codes(result: Dict[str, Any]) -> Dict[str, Any]:
    return {field: top(result, field) for field in FIELDS}


def rejected_tokens(result: Dict[str, Any]) -> List[str]:
    return [item["token"] for item in result.get("meta", {}).get("rejected_contract_no", [])]
