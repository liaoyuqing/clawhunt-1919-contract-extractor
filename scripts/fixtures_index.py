"""把 40 条夹具的编号、说明、期望值导出成表格（docs/checks/fixtures-index.log）。"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main() -> int:
    cases = json.loads((ROOT / "fixtures" / "cases.json").read_text(encoding="utf-8"))["cases"]
    lines = ["序号｜夹具｜说明｜contract_no｜sign_date｜service_start｜service_end｜end_date_derived"]
    for index, case in enumerate(cases, start=1):
        expect = case["expect"]
        lines.append(
            "｜".join(
                [
                    str(index),
                    case["id"],
                    case["note"],
                    str(expect.get("contract_no", "")),
                    str(expect.get("sign_date", "")),
                    str(expect.get("service_start", "")),
                    str(expect.get("service_end", "")),
                    str(expect.get("end_date_derived", "")),
                ]
            )
        )
    out = ROOT / "docs" / "checks" / "fixtures-index.log"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("cases=" + str(len(cases)) + " -> " + str(out.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
