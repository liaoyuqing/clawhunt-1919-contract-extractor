"""离线单文件版的自检：不依赖 extractor/ 包，也不依赖 pytest 之外的任何东西。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
STANDALONE = ROOT / "standalone" / "rule_extract_standalone.py"


def _run(*argv):
    return subprocess.run(
        [sys.executable, str(STANDALONE), *argv],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def test_standalone_selfcheck_passes():
    """一份文件、只用标准库，跑内置自检退出码为 0。"""
    proc = _run()
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "FAIL 0" in proc.stdout
    assert "PASS" in proc.stdout


def test_standalone_is_self_contained():
    """单文件版不 import 仓库内其它模块，也不 import 任何第三方包。"""
    source = STANDALONE.read_text(encoding="utf-8")
    imports = [line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "from "))]
    allowed = {"__future__", "calendar", "json", "re", "sys", "datetime"}
    for line in imports:
        module = line.split()[1].split(".")[0]
        assert module in allowed, line
        assert "extractor" not in line, line


def test_standalone_json_mode():
    proc = _run("--json", "合同编号：MSP-2026-0001  签订日期：贰零贰陆年叁月壹日")
    assert proc.returncode == 0
    assert "2026-03-01" in proc.stdout
    assert "MSP-2026-0001" in proc.stdout

