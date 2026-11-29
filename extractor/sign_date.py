"""签约日期抽取。

取值优先级（README「规则清单」R6–R9）：

1. 签署页（页码最大那一页）里带「签订日期 / 签署日期 / 签约日期 / 签定日期」标签的日期；
2. 全文任意位置带上述强标签的日期（例如落款行「甲方（盖章）：… 2026 年 3 月 1 日」）；
3. 首部「签订于 …」「本协议于 … 签订」句式；
4. 弱标签（单独的「日期」「Date」）；
5. 兜底：全文第一个日期。
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .dates import DateSpan, find_dates
from .normalize import Structure

STRONG_LABELS = (
    "签订日期", "签署日期", "签约日期", "签定日期",
    "签订时间", "签署时间", "签订于", "签署于",
    "Date of Signing", "Signing Date", "Date of Execution", "Execution Date",
)
WEAK_LABELS = ("日期", "Date")
PHRASE_RES = (
    re.compile(r"(?:签订于|签署于|签约于|订立于)\s*$"),
    re.compile(r"(?:本协议|本合同|本合约)\s*[，,]?\s*(?:于|在)\s*$"),
    re.compile(r"(?:Signed|Executed|Dated)\s+(?:on|at)?\s*$", re.IGNORECASE),
)


LABEL_GAP_MAX = 10   # 标签与日期之间最多隔这么多个字符（「签订日期：」+ 少量空白）
GAP_STOP_CHARS = "。；;，,\n"   # 中间出现断句标点，说明标签管不到这个日期


def _pick(head: str, labels: Tuple[str, ...]) -> Optional[Tuple[int, str]]:
    """在 head 里找**紧邻**日期的标签：标签之后到日期之间只允许少量分隔符。

    不做距离限制会出现「签订日期：2026 年 3 月 1 日  服务期：为期 12 个月，自 2027 年 3 月 1 日起」
    里第二个月份日期也被算成签约日期的情况。
    """
    best: Optional[Tuple[int, str]] = None
    for label in labels:
        index = head.rfind(label)
        if index < 0:
            continue
        gap = head[index + len(label):]
        if len(gap) > LABEL_GAP_MAX or any(char in gap for char in GAP_STOP_CHARS):
            continue
        if best is None or index > best[0]:
            best = (index, label)
    return best


def _label_before(line: str, offset: int) -> Optional[str]:
    """返回该日期之前最近的标签词；没有标签返回 None。"""
    head = line[:offset]
    best = _pick(head, STRONG_LABELS)
    if best is not None:
        return best[1]
    best = _pick(head, WEAK_LABELS)
    return best[1] if best is not None else None


SUFFIX_RE = re.compile(r"^[\s，,、]{0,4}(?:签订|签署|订立|签定|签订于|Signing|Signed)", re.IGNORECASE)
START_RE = re.compile(r"^[\s]{0,2}起")


def _near_phrase(text: str, start: int, end: int) -> bool:
    """日期前后是否构成「于 … 签订」句式（前置或后置都算）。"""
    head = text[max(0, start - 24):start]
    if any(pattern.search(head) for pattern in PHRASE_RES):
        return True
    return bool(SUFFIX_RE.match(text[end:end + 8]))


def _is_period_start(text: str, end: int) -> bool:
    """日期后紧跟「起」表示服务期开始，不是签约日期。"""
    return bool(START_RE.match(text[end:end + 4]))


def _score(
    span: DateSpan,
    *,
    label: Optional[str],
    on_last_page: bool,
    phrase: bool,
    period_start: bool,
) -> float:
    score = 0.50
    if label in STRONG_LABELS:
        score += 0.32
    elif label is not None:
        score += 0.12
    if label is not None and on_last_page:
        score += 0.10
    elif on_last_page:
        score += 0.02
    if phrase:
        score += 0.06
    if period_start:
        score -= 0.06
    if span.style == "cn_ymd":
        score += 0.01
    return round(max(0.05, min(0.99, score)), 4)


def extract(structure: Structure, limit: int = 3) -> Tuple[List[dict], List[dict]]:
    text = structure.text
    dates = find_dates(text)
    if not dates:
        return [], []
    last_page = max(block.page_no for block in structure.blocks)
    scored: List[Dict[str, object]] = []
    for span in dates:
        line = structure.line_at(span.char_start)
        block = structure.block_at(span.char_start)
        line_start = structure.spans[block.order][0] if block is not None else span.char_start
        offset_in_line = span.char_start - line_start
        label = _label_before(line, offset_in_line)
        phrase = _near_phrase(text, span.char_start, span.char_end)
        period_start = _is_period_start(text, span.char_end)
        page = structure.page_at(span.char_start)
        scored.append(
            {
                "value": span.value.isoformat(),
                "score": _score(
                    span,
                    label=label,
                    on_last_page=(page == last_page),
                    phrase=phrase,
                    period_start=period_start,
                ),
                "char_start": span.char_start,
                "char_end": span.char_end,
                "style": span.style,
                "label": label,
                "page_no": page,
            }
        )
    scored.sort(key=lambda item: (-float(item["score"]), int(item["char_start"])))
    return [{k: v for k, v in item.items()} for item in scored[:limit]], []
