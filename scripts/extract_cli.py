"""命令行示例：把一份结构化合同 JSON 喂给规则抽取器。

用法::

    python scripts/extract_cli.py fixtures/sample_doc.json
    python scripts/extract_cli.py --text "合同编号：X-2026-01 签订日期：2026 年 3 月 1 日"
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extractor import rule_extract_basic  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="合同字段规则抽取器")
    parser.add_argument("path", nargs="?", help="结构化合同 JSON 文件路径")
    parser.add_argument("--text", help="直接给一段纯文本")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args(argv)

    if args.text:
        structure = args.text
    elif args.path:
        with open(args.path, "r", encoding="utf-8") as handle:
            structure = json.load(handle)
    else:
        parser.error("需要 path 或 --text 其中之一")
        return 2

    result = rule_extract_basic(structure, limit=args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
