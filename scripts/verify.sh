#!/usr/bin/env bash
# 一键验证：装依赖 → 跑全量用例 → 打印退出码。
# 用法：bash scripts/verify.sh            （在仓库根目录执行）
#      PYTHON=python3.11 bash scripts/verify.sh
set -u

PY="${PYTHON:-python3}"
echo "== python =="
"$PY" -V || exit 2

echo "== install =="
"$PY" -m pip install --quiet --disable-pip-version-check -r requirements.txt || exit 3

echo "== pytest =="
"$PY" -m pytest -q
CODE=$?
echo "== exit code: $CODE =="
exit "$CODE"
