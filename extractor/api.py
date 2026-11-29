"""规则抽取器对外入口。

``rule_extract_basic(structure)`` 接受结构化合同文本（``str`` 或解析器给的树形字典），
返回四个字段各自的候选列表，每个候选带 ``score``、``char_start``、``char_end``。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import contract_no, service_period, sign_date
from .normalize import Structure, normalize

FIELDS = ("contract_no", "sign_date", "service_start", "service_end")

DEFAULT_LIMIT = 3


CONFLICT_MARGIN = 0.10
CONFLICT_FLOOR = 0.60


def _has_conflict(items: List[dict]) -> bool:
    """同字段出现「旗鼓相当的另一个值」才算冲突。

    只返回多个备选（例如签约日期的兜底候选）不等于冲突：只有当第二名的
    分数与第一名相差不超过 CONFLICT_MARGIN、且第一名本身可信
    （score >= CONFLICT_FLOOR）时，才把该字段标为 conflict=True，
    供置信度计算降分与人工核对。
    """
    scored = [(float(item.get("score") or 0.0), str(item.get("value")))
              for item in items if item.get("value")]
    if len({value for _, value in scored}) < 2:
        return False
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    top_score, top_value = scored[0]
    if top_score < CONFLICT_FLOOR:
        return False
    for score, value in scored[1:]:
        if value != top_value and score >= top_score - CONFLICT_MARGIN:
            return True
    return False


def _finalize(name: str, items: List[dict]) -> List[dict]:
    """补齐必填键并写入 conflict 标记。"""
    conflict = _has_conflict(items)
    for item in items:
        item.setdefault("value", None)
        item.setdefault("score", 0.0)
        item.setdefault("char_start", -1)
        item.setdefault("char_end", -1)
        item["conflict"] = conflict
    return items


def rule_extract_basic(structure: Any, *, limit: int = DEFAULT_LIMIT) -> Dict[str, Any]:
    """从结构化合同文本里抽取四个字段的候选列表。

    参数
    ----
    structure:
        结构化合同文本。可以是整段字符串，也可以是 ``{"pages": [...]}``、
        ``{"blocks": [...]}`` 这类解析结果（见 :mod:`extractor.normalize`）。
    limit:
        每个字段最多返回多少个候选，默认 3。

    返回
    ----
    ``dict``，键固定为 ``contract_no`` / ``sign_date`` / ``service_start`` /
    ``service_end``，值为候选列表。每个候选至少包含 ``value``、``score``、
    ``char_start``、``char_end``、``conflict``。
    """
    if limit < 1:
        raise ValueError("limit 必须 ≥ 1")
    normalized: Structure = normalize(structure)

    no_items, no_rejected = contract_no.extract(normalized, limit=limit)
    sign_items, _ = sign_date.extract(normalized, limit=limit)
    start_items, period_info = service_period.extract(normalized, limit=limit)

    end_items: List[dict] = []
    for pair in period_info["pairs"]:
        end = dict(pair["end"])
        end["paired_start"] = pair["start"]["value"]
        end["mode"] = pair["mode"]
        end_items.append(end)
    end_items.sort(key=lambda item: (-float(item.get("score", 0.0)), int(item.get("char_start", 0))))
    end_items = end_items[:limit]

    return {
        "contract_no": _finalize("contract_no", no_items),
        "sign_date": _finalize("sign_date", sign_items),
        "service_start": _finalize("service_start", start_items),
        "service_end": _finalize("service_end", end_items),
        "meta": {
            "chars": len(normalized.text),
            "blocks": len(normalized.blocks),
            "pages": max((block.page_no for block in normalized.blocks), default=0),
            "rejected_contract_no": no_rejected,
            "rule_version": "R1-R14",
        },
    }


def best_value(result: Dict[str, Any], field: str) -> Optional[str]:
    """便捷函数：取该字段得分最高候选的值。"""
    items = result.get(field) or []
    if not items:
        return None
    return items[0].get("value")
