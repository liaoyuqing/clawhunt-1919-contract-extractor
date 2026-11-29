"""跑一遍 pytest 并把真实输出（含退出码）写进 docs/checks/pytest.log。

用 subprocess 捕获，保证日志与终端输出逐字一致、编码统一为 UTF-8。
"""
from __future__ import annotations

import datetime
import os
import pathlib
import platform
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "checks" / "pytest.log"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    # 关掉全局插件自动加载：本仓库只依赖 requirements.txt 里的 pytest，
    # 免得本机别处的 asyncio 插件往日志里塞无关告警。
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    body = proc.stdout + proc.stderr
    footer = "\n".join(
        [
            "",
            "--------",
            "command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -v  (在仓库根目录执行)",
            "python: " + sys.version.split()[0],
            "pytest: " + __import__("pytest").__version__,
            "platform: " + platform.system() + " " + platform.release(),
            "exit_code: " + str(proc.returncode),
            "finished_at: " + datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
        ]
    )
    OUT.write_text(body + footer + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT), "exit=" + str(proc.returncode))
    print(body.strip().splitlines()[-1] if body.strip() else "")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())