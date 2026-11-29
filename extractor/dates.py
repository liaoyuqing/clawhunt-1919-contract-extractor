"""日期识别：四种写法统一到 ISO（YYYY-MM-DD）。

识别顺序即优先级，先匹配的写法优先占用字符区间，避免「2026.3.1」被
更宽松的规则重复识别：

1. ``YYYY 年 M 月 D 日``（年月日可用阿拉伯数字或中文数字，允许空格）；
2. ``YYYY-MM-DD`` / ``YYYY/MM/DD``；
3. ``YYYY.MM.DD``；
4. ``M 月 D 日``（无年份，仅在补齐年份后使用）。
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterator, List, Optional, Tuple

from .cnnum import CN_CHARS, cn_digits_to_int, cn_to_int, cn_year_to_int

_CN = "".join(sorted(CN_CHARS))
_YEAR_CH = _CN + "0123456789"
_MD_CH = _CN + "0123456789"

PATTERNS: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    (
        "cn_ymd",
        re.compile(
            r"(?P<year>[" + _YEAR_CH + r"]{4})\s*年\s*"
            r"(?P<month>[" + _MD_CH + r"]{1,3})\s*月\s*"
            r"(?P<day>[" + _MD_CH + r"]{1,3})\s*日"
        ),
    ),
    (
        "dash",
        re.compile(
            r"(?P<year>[12][0-9]{3})\s*[-/]\s*(?P<month>0?[1-9]|1[0-2])\s*[-/]\s*"
            r"(?P<day>0?[1-9]|[12][0-9]|3[01])(?![0-9])"
        ),
    ),
    (
        "dot",
        re.compile(
            r"(?P<year>[12][0-9]{3})\s*\.\s*(?P<month>0?[1-9]|1[0-2])\s*\.\s*"
            r"(?P<day>0?[1-9]|[12][0-9]|3[01])(?![0-9])"
        ),
    ),
    (
        "month_day",
        re.compile(
            r"(?P<month>0?[1-9]|1[0-2]|[一二三四五六七八九十]{1,3})\s*月\s*"
            r"(?P<day>0?[1-9]|[12][0-9]|3[01]|[一二三四五六七八九十]{1,3})\s*日"
        ),
    ),
)


@dataclass(frozen=True)
class DateSpan:
    """一个日期候选在全文中的位置与解析结果。"""

    value: date
    char_start: int
    char_end: int
    style: str
    has_year: bool


def _int_of(token: str, *, year: bool = False) -> int:
    token = token.strip()
    if token.isdigit():
        return int(token)
    if year:
        return cn_year_to_int(token)
    return cn_to_int(token)


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    if not (1900 <= year <= 2200):
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def iter_dates(text: str) -> Iterator[DateSpan]:
    """按优先级扫描全文，产出互不重叠的日期候选，按位置升序。"""
    taken: List[Tuple[int, int]] = []
    found: List[DateSpan] = []
    for style, pattern in PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.start(), match.end()
            if any(start < t_end and t_start < end for t_start, t_end in taken):
                continue
            groups = match.groupdict()
            if not groups.get("year"):
                # 只有「M 月 D 日」而没有年份：年份需由调用方补齐，本级不上报
                continue
            try:
                month = _int_of(groups["month"])
                day = _int_of(groups["day"])
                year = _int_of(groups["year"], year=True)
            except ValueError:
                continue
            value = _safe_date(year, month, day)
            if value is None:
                continue
            taken.append((start, end))
            found.append(
                DateSpan(
                    value=value,
                    char_start=start,
                    char_end=end,
                    style=style,
                    has_year=True,
                )
            )
    found.sort(key=lambda item: item.char_start)
    for item in found:
        yield item


def find_dates(text: str) -> List[DateSpan]:
    return list(iter_dates(text))


def parse_iso(value: str) -> Optional[date]:
    """``2026-03-01`` → date；不合法返回 None。"""
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def add_months(start: date, months: int) -> date:
    """起始日 + N 个月；目标月没有该日时取该月最后一天。"""
    if months < 0:
        raise ValueError("月数不能为负")
    total = (start.year * 12 + (start.month - 1)) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(start.day, last_day))


def derive_end_date(start: date, months: int) -> date:
    """结束日 = 起始日 + N 个月 − 1 天。"""
    return add_months(start, months) - timedelta(days=1)
