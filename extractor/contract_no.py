r"""合同编号抽取。

规则（与 README「规则清单」的 R1–R5 一一对应）：

* 锚点词：``合同编号``、``合同号码``、``编号``、``Contract No.``、``Contract No``、
  ``Agreement No.``、``No.``（英文大小写不敏感）；
* 锚点之后 40 个字符窗口内，取第一个形如 ``[A-Za-z0-9][A-Za-z0-9\-/\.]{5,31}`` 的串；
* 排除纯日期（``2026-03-01``、``2026.3.1``、``20260301``）；
* 排除纯数字长串（去掉分隔符后全为数字且长度 ≥ 6，覆盖手机号、座机、流水号）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from .normalize import Structure

WINDOW = 40
# 需求原文：锚点后 40 字符窗口内匹配 [A-Z0-9\-/]{6,32}。
# 字符集与长度都与原文逐字一致；前面的先行断言只额外要求首字符是字母或数字，
# 避免把 "-2026-001" 这种以分隔符开头的片段当成编号。
TOKEN_RE = re.compile(r"(?=[A-Z0-9\-/]{6,32})[A-Z0-9][A-Z0-9\-/]{5,31}")
ANCHOR_RE = re.compile(
    r"(合同编号|合同号|合同号码|协议书编号|协议编号|编号|"
    r"Contract\s*No\.?|Agreement\s*No\.?|No\.)",
    re.IGNORECASE,
)
_SPECIFIC = ("合同编号", "合同号码", "协议书编号", "协议编号", "Contract No", "Agreement No")
_PHONE_MOBILE = re.compile(r"1[3-9][0-9]{9}")
_PHONE_LAND = re.compile(r"0[0-9]{2,3}[0-9]{7,8}")
_PHONE_HOT = re.compile(r"(400|800)[0-9]{7}")
_DATE_LIKE = re.compile(r"((19|20)[0-9]{2})[-/.]([0-9]{1,2})[-/.]([0-9]{1,2})")
_DATE_PACKED = re.compile(r"(19|20)[0-9]{2}(0[1-9]|1[0-2])(0[1-9]|[12][0-9]|3[01])")


@dataclass(frozen=True)
class Rejection:
    reason: str
    token: str


def _digits(token: str) -> str:
    return re.sub(r"[^0-9]", "", token)


def is_phone_like(token: str) -> bool:
    """手机号（可带 ``-`` 分隔）、座机、400/800 热线。"""
    digits = _digits(token)
    if _PHONE_MOBILE.fullmatch(digits):
        return True
    if "-" in token and (_PHONE_LAND.fullmatch(digits) or _PHONE_HOT.fullmatch(digits)):
        return True
    if _PHONE_HOT.fullmatch(digits) and len(digits) == 10:
        return True
    return False


def is_date_like(token: str) -> bool:
    """纯日期串：``2026-03-01`` / ``2026/3/1`` / ``2026.03.01`` / ``20260301``。"""
    if _DATE_LIKE.fullmatch(token) or _DATE_PACKED.fullmatch(token):
        return True
    return False


def is_pure_number(token: str) -> bool:
    """去掉 -/ 后全为数字且长度 ≥ 6：视为纯数字长串。"""
    digits = _digits(token)
    stripped = re.sub(r"[-/]", "", token)
    return bool(token) and stripped.isdigit() and len(digits) >= 6


def _has_letter(token: str) -> bool:
    return any(ch.isalpha() and ch.isascii() for ch in token)


def classify(token: str) -> Optional[Rejection]:
    """返回拒绝原因；可接受时返回 None。"""
    if is_date_like(token):
        return Rejection("pure_date", token)
    if is_phone_like(token):
        return Rejection("phone_like", token)
    if not _has_letter(token) and is_pure_number(token):
        return Rejection("pure_number", token)
    return None


def _anchor_rank(anchor: str) -> int:
    normalized = re.sub(r"\s+", " ", anchor.strip())
    for index, word in enumerate(_SPECIFIC):
        if normalized.lower().startswith(word.lower()):
            return index
    return len(_SPECIFIC)


def _score(anchor: str, token: str, distance: int) -> float:
    score = 0.90
    rank = _anchor_rank(anchor)
    score -= 0.03 * rank
    score -= min(distance, WINDOW) / float(WINDOW) * 0.12
    if "-" in token or "/" in token:
        score += 0.03
    if len(token) >= 10:
        score += 0.02
    return round(max(0.05, min(0.99, score)), 4)


def extract(structure: Structure, limit: int = 3) -> Tuple[List[dict], List[dict]]:
    """返回（候选列表, 被排除的样例）。"""
    text = structure.text
    candidates: List[dict] = []
    rejected: List[dict] = []
    seen: set = set()
    for anchor in ANCHOR_RE.finditer(text):
        if len(candidates) >= limit:
            break
        window_start = anchor.end()
        window = text[window_start:window_start + WINDOW]
        # 锚点词大小写不敏感（应付 contract no.），编号本身按需求只收大写，
        # 故窗口统一大写化后再匹配，避免小写锚点配小写编号被静默漏抽。
        window_upper = window.upper()
        for token_match in TOKEN_RE.finditer(window_upper):
            token = token_match.group(0).strip("-/")
            if len(token) < 6:
                continue
            start = window_start + token_match.start()
            end = start + len(token)
            if (start, end) in seen:
                continue
            rejection = classify(token)
            if rejection is not None:
                rejected.append(
                    {
                        "token": token,
                        "reason": rejection.reason,
                        "char_start": start,
                        "char_end": end,
                        "anchor": anchor.group(0),
                    }
                )
                continue
            seen.add((start, end))
            distance = token_match.start()
            candidates.append(
                {
                    "value": token,
                    "score": _score(anchor.group(0), token, distance),
                    "char_start": start,
                    "char_end": end,
                    "anchor": anchor.group(0),
                    "page_no": structure.page_at(start),
                }
            )
            break
    candidates.sort(key=lambda item: (-item["score"], item["char_start"]))
    return candidates[:limit], rejected
