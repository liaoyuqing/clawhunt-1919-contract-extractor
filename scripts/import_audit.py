"""依赖审计：把 extractor/、standalone/、integration/ 里的每一条 import 摊开，
逐条判定属于标准库还是第三方，结果写进 docs/checks/import-audit.log。

判定用 sys.stdlib_module_names（3.10+ 标准库模块名单），不看本机装了什么，
因此结论与运行环境无关。
"""
from __future__ import annotations

import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "checks" / "import-audit.log"
PACKAGES = ("extractor", "standalone", "integration")
LOCAL = {"extractor", "integration", "standalone"}


def _imports(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name, None
        elif isinstance(node, ast.ImportFrom):
            yield node.lineno, ("." * node.level) + (node.module or ""), None


def classify(module: str) -> str:
    name = module.lstrip(".")
    if module.startswith(".") or name.split(".")[0] in LOCAL:
        return "local"
    root = name.split(".")[0]
    if root in sys.stdlib_module_names or root == "__future__":
        return "stdlib"
    return "THIRD-PARTY"


def main() -> int:
    rows, bad = [], []
    for package in PACKAGES:
        for path in sorted((ROOT / package).rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            rel = path.relative_to(ROOT).as_posix()
            for lineno, module, _ in _imports(path):
                kind = classify(module)
                rows.append("%-34s %-4d %-14s %s" % (rel, lineno, kind, module))
                if kind == "THIRD-PARTY":
                    bad.append(rel + ":" + str(lineno) + " " + module)
    header = "%-34s %-4s %-14s %s" % ("file", "line", "kind", "module")
    footer = [
        "",
        "--------",
        "files_scanned: " + str(len({row.split()[0] for row in rows})),
        "imports_total: " + str(len(rows)),
        "third_party: " + (", ".join(bad) if bad else "none"),
        "python: " + sys.version.split()[0],
        "exit_code: " + ("1" if bad else "0"),
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join([header] + rows + footer) + "\n", encoding="utf-8", newline="\n")
    print("imports=" + str(len(rows)) + " third_party=" + (str(len(bad)) if bad else "0"))
    for item in bad:
        print("THIRD-PARTY " + item)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
