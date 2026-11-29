"""服务期限抽取：起始日、结束日与「按月数推算」标记。

支持三种写法（README 规则清单 R10–R14）：

1. ``自 2026 年 3 月 1 日起至 2027 年 2 月 28 日止``（起止句，含「起/至/到/止」变体）；
2. ``为期 12 个月，自 2026 年 3 月 1 日起``（只有起始日 + 月数 → 推算结束日）；
3. ``服务期一年`` / ``服务期限为贰年`` / ``合同期 18 个月``（只有月数，无起始日）。

推算规则（README 公开）：结束日 = 起始日 + N 个月 − 1 天；
目标月没有该日时先取该月最后一天再减 1 天。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from .cnnum import CN_CHARS, cn_to_int
from .dates import DateSpan, derive_end_date, find_dates
from .normalize import Structure

CN = "".join(sorted(CN_CHARS))

MONTH_UNIT = r"(?:个?月|months?)"
YEAR_UNIT = r"(?:年|years?)"
DAY_UNIT = r"(?:天|日|days?)"

DURATION_RE = re.compile(
    r"(?:为期|期限为|期限|服务期(?:为|限)?|合同期(?:为|限)?|有效期(?:为)?|租期(?:为)?|"
    r"期间(?:为)?|共)\s*"
    r"(?P<num>[0-9]{1,3}|[" + CN + r"]{1,8})\s*"
    r"(?P<unit>" + MONTH_UNIT + r"|" + YEAR_UNIT + r")",
)
BARE_DURATION_RE = re.compile(
    r"(?:为期|期限|服务期|合同期|有效期|租期|共)\s*"
    r"(?P<num>[0-9]{1,3}|[" + CN + r"]{1,8})\s*"
    r"(?P<unit>" + MONTH_UNIT + r"|" + YEAR_UNIT + r")",
)
RANGE_CONNECTORS = ("-", "–", "—", "－", "~", "～", "至", "到")
RANGE_WORDS = ("起至", "起止", "至", "到")
RANGE_GAP_MAX = 24


def _is_range_gap(gap: str) -> bool:
    """两个日期之间的这段文字是否表示「起 … 止」区间。

    只认短连接词：过长、或中间夹着合同编号的「-」都算无效，
    否则「2026-07-31 止。合同编号：CONF-2026-B2」会被误当成区间。
    """
    text = gap.strip()
    if not text or len(text) > RANGE_GAP_MAX:
        return False
    if text in RANGE_CONNECTORS:
        return True
    core = text.strip(" ，,、。.：:;；")
    if core in RANGE_CONNECTORS or core.strip("起止") in RANGE_CONNECTORS:
        return True
    # 「起，试用期 3 个月，至 」这类中间带补充说明的区间
    if text.startswith("起") and re.search(r"(?:起至|起止|至|到)\s*$", text):
        return True
    if re.search(r"\b(?:to|until|through|till)\s*$", text, re.IGNORECASE):
        return True
    if text[-1] in "~～—–-":
        return True
    return False


@dataclass(frozen=True)
class Duration:
    months: int
    char_start: int
    char_end: int
    raw: str


def _num(token: str) -> Optional[int]:
    token = token.strip()
    if not token:
        return None
    if token.isdigit():
        return int(token)
    try:
        return cn_to_int(token)
    except ValueError:
        return None


def _to_months(num: int, unit: str) -> int:
    if unit.startswith("个月") or unit.startswith("月") or unit.startswith("month"):
        return num
    if unit.startswith("年") or unit.startswith("year"):
        return num * 12
    raise ValueError("未知单位: " + unit)


def find_durations(text: str) -> List[Duration]:
    """按出现顺序给出「N 个月 / N 年」的时长描述。"""
    found: List[Duration] = []
    taken: List[Tuple[int, int]] = []
    for pattern in (DURATION_RE, BARE_DURATION_RE):
        for match in pattern.finditer(text):
            start, end = match.start(), match.end()
            if any(start < t_end and t_start < end for t_start, t_end in taken):
                continue
            num = _num(match.group("num"))
            if num is None or num <= 0 or num > 600:
                continue
            try:
                months = _to_months(num, match.group("unit"))
            except ValueError:
                continue
            taken.append((start, end))
            found.append(Duration(months=months, char_start=start, char_end=end, raw=match.group(0)))
    found.sort(key=lambda item: item.char_start)
    return found


def _duration_near(durations: List[Duration], offset: int, radius: int = 120) -> Optional[Duration]:
    """取与 offset 距离最近、且在 radius 字符内的时长描述。"""
    best: Optional[Duration] = None
    best_distance = radius + 1
    for item in durations:
        if item.char_start <= offset <= item.char_end:
            distance = 0
        else:
            distance = min(abs(item.char_start - offset), abs(item.char_end - offset))
        if distance <= radius and distance < best_distance:
            best = item
            best_distance = distance
    return best


def _range_pair(dates: List[DateSpan]) -> Optional[Tuple[DateSpan, DateSpan]]:
    """找「起 … 止」成对的日期。没有成对时返回 None。"""
    if len(dates) < 2:
        return None
    return dates[0], dates[1]


def _overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def extract(structure: Structure, limit: int = 4) -> Tuple[List[dict], dict]:
    """返回（service_start 候选, 附加信息）。

    附加信息里带 ``pairs``：每对 start/end 候选的配对结果，
    供 :mod:`extractor.api` 决定 `end_date_derived` 与 `conflict`。
    """
    text = structure.text
    dates = find_dates(text)
    durations = find_durations(text)
    starts: List[dict] = []
    pairs: List[dict] = []
    used_ends = set()

    # ---- 写法 1：起止句 ----
    for index in range(len(dates) - 1):
        first, second = dates[index], dates[index + 1]
        gap = text[first.char_end:second.char_start]
        if not _is_range_gap(gap):
            continue
        duration = _duration_near(durations, first.char_start)
        score = 0.93
        if len(gap.strip()) <= 12:
            score += 0.03
        start_item = {
            "value": first.value.isoformat(),
            "score": round(min(0.99, score), 4),
            "char_start": first.char_start,
            "char_end": first.char_end,
            "style": first.style,
            "page_no": structure.page_at(first.char_start),
            "mode": "range",
        }
        end_item = {
            "value": second.value.isoformat(),
            "score": round(min(0.99, score) - 0.01, 4),
            "char_start": second.char_start,
            "char_end": second.char_end,
            "style": second.style,
            "page_no": structure.page_at(second.char_start),
            "end_date_derived": False,
            "derivation": None,
        }
        starts.append(start_item)
        pairs.append(
            {
                "start": start_item,
                "end": end_item,
                "mode": "range",
                "months": duration.months if duration else None,
            }
        )
        used_ends.add((second.char_start, second.char_end))

    # ---- 写法 2：起始日 + 月数，推算结束日 ----
    for duration in durations:
        anchor = None
        for span in dates:
            if _overlaps(duration.char_start, duration.char_end, span.char_start, span.char_end):
                continue
            distance = min(abs(span.char_end - duration.char_start), abs(span.char_start - duration.char_end))
            if distance <= 120 and (anchor is None or distance < anchor[0]):
                anchor = (distance, span)
        if anchor is None:
            continue
        span = anchor[1]
        if (span.char_start, span.char_end) in used_ends:
            continue
        if any(item["char_start"] == span.char_start for item in starts):
            continue
        derived_end = derive_end_date(span.value, duration.months)
        score = 0.82 - min(anchor[0], 120) / 120.0 * 0.05
        start_item = {
            "value": span.value.isoformat(),
            "score": round(score, 4),
            "char_start": span.char_start,
            "char_end": span.char_end,
            "style": span.style,
            "page_no": structure.page_at(span.char_start),
            "mode": "duration",
        }
        pairs.append(
            {
                "start": start_item,
                "end": {
                    "value": derived_end.isoformat(),
                    "score": round(score - 0.02, 4),
                    "char_start": duration.char_start,
                    "char_end": duration.char_end,
                    "end_date_derived": True,
                    "derivation": {
                        "rule": "end = start + N months - 1 day",
                        "months": duration.months,
                        "start": span.value.isoformat(),
                        "duration_text": duration.raw,
                    },
                },
                "mode": "duration",
                "months": duration.months,
            }
        )
        starts.append(start_item)

    # ---- 写法 3：只有月数，无起始日 ----
    if not starts and durations:
        starts.append(
            {
                "value": None,
                "score": 0.30,
                "char_start": durations[0].char_start,
                "char_end": durations[0].char_end,
                "style": "duration_only",
                "page_no": structure.page_at(durations[0].char_start),
                "mode": "duration_only",
                "months": durations[0].months,
            }
        )

    starts.sort(key=lambda item: (-item["score"], item["char_start"]))
    return starts[:limit], {"pairs": pairs, "durations": [d.months for d in durations]}
