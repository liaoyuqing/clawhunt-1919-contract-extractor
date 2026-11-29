"""让 ``pytest`` 在仓库根直接可跑（无需 pip install -e）。"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURE_PATH = ROOT / "fixtures" / "cases.json"


def load_cases():
    with FIXTURE_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)["cases"]
