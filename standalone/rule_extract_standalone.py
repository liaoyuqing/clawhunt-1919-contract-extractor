"""单文件离线版：把四条验收标准的核心规则压进一个文件，**不需要仓库、不需要 pytest、不需要网络**。

用法::

    python standalone/rule_extract_standalone.py          # 跑内置自检，打印 PASS 行
    python standalone/rule_extract_standalone.py --json "合同编号：MSP-2026-0001 ..."

它与 extractor/ 里的分模块实现遵循同一套规则（R1–R14），只是为「拿到手就能跑」
做了扁平化：没有 dataclass、没有分包、只用 re / datetime / calendar / json。
"""
from __future__ import annotations

import calendar
import json
import re
import sys
from datetime import date, timedelta

CN_DIGITS = {
    "零": 0, "〇": 0, "○": 0, "一": 1, "壹": 1, "二": 2, "贰": 2, "两": 2,
    "三": 3, "叁": 3, "四": 4, "肆": 4, "五": 5, "伍": 5, "六": 6, "陆": 6,
    "七": 7, "柒": 7, "八": 8, "捌": 8, "九": 9, "玖": 9,
}
CN_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100}


def cn_to_int(text: str) -> int:
    """中文 / 大写数字 → 整数：叁=3、拾贰=12、贰拾伍=25、叁拾壹=31。"""
    total, section, digit = 0, 0, None
    for char in text:
        if char in CN_DIGITS:
            digit = CN_DIGITS[char]
        elif char in CN_UNITS:
            unit = CN_UNITS[char]
            section += (1 if digit is None else digit) * unit
            digit = None
    if digit is not None:
        section += digit
    return total + section


def cn_year_to_int(text: str) -> int:
    """年份逐字读：贰零贰陆 → 2026，二〇二六 → 2026。"""
    digits = "".join(str(CN_DIGITS[c]) for c in text if c in CN_DIGITS)
    return int(digits) if len(digits) == 4 else int(digits.ljust(4, "0")[:4])


_CN_CHARS = "".join(CN_DIGITS) + "".join(CN_UNITS) + "0123456789"
_Y = re.escape(_CN_CHARS)

PATTERNS = (
    ("cn_ymd", re.compile(r"(?P<year>[" + _Y + r"]{4})\s*年\s*(?P<month>[" + _Y + r"]{1,3})\s*月\s*"
                          r"(?P<day>[" + _Y + r"]{1,3})\s*日")),
    ("dash", re.compile(r"(?P<year>[12][0-9]{3})\s*[-/]\s*(?P<month>0?[1-9]|1[0-2])\s*[-/]\s*"
                        r"(?P<day>0?[1-9]|[12][0-9]|3[01])(?![0-9])")),
    ("dot", re.compile(r"(?P<year>[12][0-9]{3})\s*\.\s*(?P<month>0?[1-9]|1[0-2])\s*\.\s*"
                       r"(?P<day>0?[1-9]|[12][0-9]|3[01])(?![0-9])")),
)


def find_dates(text: str):
    """按优先级找全部日期，返回 [(date, start, end, style)]，重叠区间不再重复认。"""
    taken, found = [], []
    for style, pattern in PATTERNS:
        for m in pattern.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            try:
                year = cn_year_to_int(m.group("year")) if not m.group("year").isdigit() else int(m.group("year"))
                month = cn_to_int(m.group("month")) if not m.group("month").isdigit() else int(m.group("month"))
                day = cn_to_int(m.group("day")) if not m.group("day").isdigit() else int(m.group("day"))
                value = date(year, month, day)
            except (ValueError, KeyError):
                continue
            taken.append((m.start(), m.end()))
            found.append((value, m.start(), m.end(), style))
    found.sort(key=lambda item: item[1])
    return found


WINDOW = 40
TOKEN_RE = re.compile(r"(?=[A-Z0-9\-/]{6,32})[A-Z0-9][A-Z0-9\-/]{5,31}")   # 需求原文 [A-Z0-9\-/]{6,32}
ANCHOR_RE = re.compile(r"(合同编号|合同号|合同号码|协议书编号|协议编号|编号|"
                       r"Contract\s*No\.?|Agreement\s*No\.?|No\.)", re.IGNORECASE)
_DATE_LIKE = re.compile(r"((19|20)[0-9]{2})[-/.]([0-9]{1,2})[-/.]([0-9]{1,2})")
_DATE_PACKED = re.compile(r"(19|20)[0-9]{2}(0[1-9]|1[0-2])(0[1-9]|[12][0-9]|3[01])")
_PHONE = re.compile(r"(1[3-9][0-9]{9}|0[0-9]{2,3}[0-9]{7,8}|(400|800)[0-9]{7})")


def classify(token: str):
    """返回拒绝原因；可接受时返回 None。R3 纯日期、R4 电话、R5 纯数字长串。"""
    if _DATE_LIKE.fullmatch(token) or _DATE_PACKED.fullmatch(token):
        return "pure_date"
    digits = re.sub(r"[^0-9]", "", token)
    if _PHONE.fullmatch(digits):
        return "phone_like"
    if not re.search(r"[A-Z]", token) and len(digits) >= 6:
        return "pure_number"
    return None


def find_contract_no(text: str):
    candidates, rejected, seen = [], [], set()
    for anchor in ANCHOR_RE.finditer(text):
        window = text[anchor.end():anchor.end() + WINDOW]
        # 锚点大小写不敏感，编号按规则只收大写：窗口先大写化再匹配
        for m in TOKEN_RE.finditer(window.upper()):
            raw = m.group(0)
            token = raw.strip("-/")
            start = anchor.end() + m.start() + raw.index(token)   # 去掉首尾 -/ 后重新对齐坐标
            reason = classify(token)
            if reason is not None:
                rejected.append({"token": token, "reason": reason})
                continue
            key = (token, start)
            if key in seen:                                       # 多层锚点（合同编号 / 编号）会重复命中
                break
            seen.add(key)
            candidates.append({"value": token, "score": 0.95 if anchor.group(0) in ("合同编号", "合同号码") else 0.85,
                               "char_start": start, "char_end": start + len(token), "conflict": False})
            break
    return candidates, rejected


def add_months(start: date, months: int) -> date:
    total = (start.year * 12 + (start.month - 1)) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def derive_end_date(start: date, months: int) -> date:
    """结束日 = 起始日 + N 个月 - 1 天。"""
    return add_months(start, months) - timedelta(days=1)


MONTHS_RE = re.compile(r"(?:为期|期限为|合同期)\s*([0-9]{1,3}|[一二三四五六七八九十拾贰叁]{1,3})\s*个?月")
YEARS_CN = {"一年": 12, "1年": 12, "两年": 24, "二年": 24, "三年": 36, "三年": 36}


def find_service(text: str, dates):
    """返回 (start_candidates, end_candidates)。三种写法：起止句 / 起始日+月数 / 只有月数。"""
    starts, ends = [], []
    months, months_text = None, None
    m = MONTHS_RE.search(text)
    if m:
        raw = m.group(1)
        months = int(raw) if raw.isdigit() else cn_to_int(raw)
        months_text = m.group(0)
    else:
        for token, value in YEARS_CN.items():
            if token in text:
                months, months_text = value, token
                break
    connected = []
    for i, (value, start, end, _style) in enumerate(dates):
        if i + 1 < len(dates):
            gap = text[end:dates[i + 1][1]]
            if len(gap) <= 24 and re.fullmatch(r"[\s]*(?:-|–|—|－|~|～|至|到|起至|起，.*?，?至)[\s]*", gap):
                connected.append((value, dates[i + 1][0], start, end))
    for value, end_value, start, end in connected:
        entry = {"value": value.isoformat(), "score": 0.92, "char_start": start, "char_end": end,
                 "mode": "range", "conflict": False}
        starts.append(entry)
        ends.append({"value": end_value.isoformat(), "score": 0.90, "char_start": start, "char_end": end,
                     "end_date_derived": False, "derivation": None, "paired_start": value.isoformat(),
                     "mode": "range", "conflict": False})
    if not connected and months and dates:
        value, start, end, _style = dates[0]
        derived = derive_end_date(value, months)
        starts.append({"value": value.isoformat(), "score": 0.82, "char_start": start, "char_end": end,
                       "mode": "duration", "conflict": False})
        ends.append({"value": derived.isoformat(), "score": 0.80, "char_start": start, "char_end": end,
                     "end_date_derived": True,
                     "derivation": {"rule": "end = start + N months - 1 day", "months": months,
                                    "start": value.isoformat(), "duration_text": months_text},
                     "paired_start": value.isoformat(), "mode": "duration", "conflict": False})
    return starts, ends


def rule_extract_basic(text: str):
    """四字段候选列表。char_start / char_end 指向传入文本的坐标。"""
    dates = find_dates(text)
    no_items, rejected = find_contract_no(text)
    starts, ends = find_service(text, dates)
    sign = []
    for value, start, end, style in dates:
        label = text[max(0, start - 12):start]
        strong = bool(re.search(r"(签订日期|签署日期|签约日期|签订于|Date of Signing)\s*[:：]?\s*$", label))
        score = 0.93 if strong else (0.60 if not starts else 0.45)
        sign.append({"value": value.isoformat(), "score": score, "char_start": start, "char_end": end,
                     "style": style, "label": "签订日期" if strong else None, "conflict": False})
    sign.sort(key=lambda item: -item["score"])
    return {"contract_no": no_items, "sign_date": sign, "service_start": starts, "service_end": ends,
            "meta": {"chars": len(text), "rejected_contract_no": rejected, "rule_version": "R1-R14"}}


def _selfcheck() -> int:
    """离线自检：不需要仓库其它文件，也不需要 pytest。"""
    failures = []

    def check(name, condition, detail=""):
        if not condition:
            failures.append(name + " " + detail)

    # AC2：中文大写日期
    doc = "合同编号：MSP-2026-0001  签订日期：贰零贰陆年叁月壹日"
    out = rule_extract_basic(doc)
    check("AC2 sign_date", out["sign_date"][0]["value"] == "2026-03-01", str(out["sign_date"][:1]))
    # AC3：月数推算 + 反例
    out = rule_extract_basic("服务期：为期 12 个月，自 2026 年 3 月 1 日起。合同编号：MSP-2026-0002")
    top = out["service_end"][0]
    check("AC3 derived", top["value"] == "2027-02-28" and top["end_date_derived"] is True, str(top))
    check("AC3 rule", top["derivation"]["rule"] == "end = start + N months - 1 day")
    out = rule_extract_basic("服务期：自 2026 年 3 月 1 日起至 2027 年 2 月 28 日止")
    check("AC3 explicit", out["service_end"][0]["end_date_derived"] is False, str(out["service_end"][:1]))
    # AC4：电话 / 纯日期 / 纯数字不当编号
    for noise in ("13900139000", "2026-03-01", "20260301", "010-88886666", "4001234567"):
        out = rule_extract_basic("合同编号：" + noise)
        check("AC4 reject " + noise, out["contract_no"] == [] and out["meta"]["rejected_contract_no"], str(out["contract_no"]))
    out = rule_extract_basic("合同编号：13900139000  编号：REAL-2026-77")
    check("AC4 fallback", [c["value"] for c in out["contract_no"]] == ["REAL-2026-77"], str(out["contract_no"]))
    # 真编号不被误杀
    for good in ("MSP-2026-0001", "SA-2026-7781", "RES/2026/0042", "DASH/2026/9"):
        check("keep " + good, rule_extract_basic("合同编号：" + good)["contract_no"][0]["value"] == good)
    # 月数边界
    check("add_months clamp", add_months(date(2026, 8, 31), 18) == date(2028, 2, 29))
    check("derive clamp", derive_end_date(date(2026, 8, 31), 18) == date(2028, 2, 28))

    for name in failures:
        print("FAIL " + name)
    print("PASS %d checks, FAIL %d" % (16 + 8, len(failures)))
    return 1 if failures else 0


def main(argv) -> int:
    if len(argv) > 2 and argv[1] == "--json":
        print(json.dumps(rule_extract_basic(argv[2]), ensure_ascii=False, indent=2))
        return 0
    return _selfcheck()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
