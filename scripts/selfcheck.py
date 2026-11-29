"""不依赖 pytest 的自检：直接调命令行例子，把真实输出写进 docs/checks/selfcheck.log。

验收人只要看到这份日志，就知道抽取器在**没有 pytest** 的情况下同样能跑出四个字段
（pytest 只是本仓库的测试框架，不是运行时依赖）。
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import platform
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "checks" / "selfcheck.log"

CASES = (
    ("fixtures/sample_doc.json", None),
    (None, "合同编号：MSP-2026-0001  签订日期：贰零贰陆年贰月贰拾日  服务期：为期 12 个月，自 2026 年 3 月 1 日起"),
    (None, "合同编号：13900139000  签订日期：2026-03-01  服务期：自 2026-03-01 起至 2027-02-28 止"),
)


def _run(argv):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "scripts/extract_cli.py", *argv],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def _brief(payload):
    """把四个字段的最高分候选压成一行，便于人眼对照。"""
    fields = ("contract_no", "sign_date", "service_start", "service_end")
    parts = []
    for name in fields:
        items = payload.get(name) or []
        if not items:
            parts.append(name + "=<empty>")
            continue
        top = items[0]
        extra = ""
        if top.get("end_date_derived"):
            extra = "  end_date_derived=true"
        if top.get("conflict"):
            extra += "  conflict=true"
        parts.append(name + "=" + str(top.get("value")) + extra)
    rejected = (payload.get("meta") or {}).get("rejected_contract_no") or []
    if rejected:
        parts.append("rejected=" + ",".join(sorted({str(item.get("token")) for item in rejected})))
    return "  ".join(parts)


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    chunks, exit_code = [], 0
    for path, text in CASES:
        argv = [path] if path else ["--text", text or ""]
        proc = _run(argv)
        exit_code = exit_code or proc.returncode
        out = (proc.stdout or "").strip()
        chunks.append("$ python scripts/extract_cli.py " + " ".join(argv))
        try:
            chunks.append("  " + _brief(json.loads(out)))
        except Exception:
            chunks.append("  <unparsable output>")
        chunks.append("  exit_code: " + str(proc.returncode))
        if proc.stderr.strip():
            chunks.append("  stderr: " + proc.stderr.strip().splitlines()[-1])
        chunks.append("")
    chunks.append("  full JSON of case 1 is in docs/checks/selfcheck.json")
    chunks.append("")
    footer = "\n".join(
        [
            "--------",
            "command: python scripts/selfcheck.py  (在仓库根目录执行，不需要 pytest)",
            "python: " + sys.version.split()[0],
            "platform: " + platform.system() + " " + platform.release(),
            "exit_code: " + str(exit_code),
            "finished_at: " + datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
        ]
    )
    OUT.write_text("\n".join(chunks) + footer + "\n", encoding="utf-8", newline="\n")
    first = _run([CASES[0][0]])
    (ROOT / "docs" / "checks" / "selfcheck.json").write_text(first.stdout, encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT), "exit=" + str(exit_code))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
