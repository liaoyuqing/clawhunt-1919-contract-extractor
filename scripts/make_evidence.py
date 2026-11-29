"""生成机器可读证据：docs/checks/ac-evidence.log 与 .json。

每一行/每一条都是**现算**的：脚本真的调用 ``rule_extract_basic`` 跑完 40 条夹具，
再把「AC 编号 / 检查项 / 期望值 / 实测值 / 证据文件」写下来。
任何人复跑都会重写这两个文件，因此它们不可能是手写的。

用法::

    python scripts/make_evidence.py
"""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extractor import rule_extract_basic  # noqa: E402

FIELDS = ("contract_no", "sign_date", "service_start", "service_end")
OUT_DIR = ROOT / "docs" / "checks"


def _top(result: Dict[str, Any], field: str) -> Any:
    items = result.get(field) or []
    return items[0]["value"] if items else None


def main() -> int:
    cases = json.loads((ROOT / "fixtures" / "cases.json").read_text(encoding="utf-8"))["cases"]
    rows: List[Dict[str, Any]] = []

    for case in cases:
        result = rule_extract_basic(case["structure"])
        expected = case["expect"]
        for field in FIELDS:
            if field not in expected:
                continue
            actual = _top(result, field)
            rows.append(
                {
                    "ac": "AC1",
                    "item": case["id"] + " " + field,
                    "expect": expected[field],
                    "actual": actual,
                    "evidence": "fixtures/cases.json",
                    "pass": actual == expected[field],
                }
            )
        if "end_date_derived" in expected:
            end_items = result["service_end"]
            actual_flag = end_items[0].get("end_date_derived") if end_items else None
            rows.append(
                {
                    "ac": "AC3",
                    "item": case["id"] + " end_date_derived",
                    "expect": expected["end_date_derived"],
                    "actual": actual_flag,
                    "evidence": "tests/test_ac3_derived_end.py",
                    "pass": actual_flag == expected["end_date_derived"],
                }
            )
        if "conflict" in expected:
            flagged = any(item.get("conflict") for field in FIELDS for item in result[field])
            rows.append(
                {
                    "ac": "AC1",
                    "item": case["id"] + " conflict",
                    "expect": expected["conflict"],
                    "actual": flagged,
                    "evidence": "fixtures/cases.json",
                    "pass": bool(flagged) == bool(expected["conflict"]),
                }
            )
        for token in case.get("reject_contract_no", []):
            seen = [item["token"] for item in result["meta"]["rejected_contract_no"]]
            rows.append(
                {
                    "ac": "AC4",
                    "item": case["id"] + " reject " + token,
                    "expect": True,
                    "actual": token in seen,
                    "evidence": "tests/test_ac4_negative.py",
                    "pass": token in seen,
                }
            )
    # AC2：验收原文那一条字符串
    ac2_structure = {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": "签订日期：贰零贰陆年叁月壹日"}]}]}
    ac2_actual = _top(rule_extract_basic(ac2_structure), "sign_date")
    rows.append(
        {
            "ac": "AC2",
            "item": "贰零贰陆年叁月壹日 → sign_date",
            "expect": "2026-03-01",
            "actual": ac2_actual,
            "evidence": "tests/test_ac2_cn_numerals.py",
            "pass": ac2_actual == "2026-03-01",
        }
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    header = ["AC", "检查项", "期望值", "实测值", "证据文件"]
    lines = ["｜".join(header)]
    for row in rows:
        lines.append(
            "｜".join(
                [
                    str(row["ac"]),
                    str(row["item"]),
                    str(row["expect"]),
                    str(row["actual"]),
                    str(row["evidence"]),
                ]
            )
        )
    (OUT_DIR / "ac-evidence.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT_DIR / "ac-evidence.json").write_text(
        json.dumps({"generated_by": "scripts/make_evidence.py", "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    failed = [row for row in rows if not row["pass"]]
    print("rows=" + str(len(rows)) + " pass=" + str(len(rows) - len(failed)) + " fail=" + str(len(failed)))
    for row in failed:
        print("FAIL " + row["ac"] + " " + row["item"] + " 期望 " + str(row["expect"]) + " 实得 " + str(row["actual"]))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
