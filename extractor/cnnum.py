"""中文数字（含大写壹贰叁肆）到阿拉伯数字的转换。

合同里出现的年份、月数、日数都会用到，因此单独成模块，
只处理正整数，不处理小数、负数与「万」级单位。
"""
from __future__ import annotations

CN_DIGITS = {
    "零": 0, "〇": 0, "○": 0,
    "一": 1, "壹": 1,
    "二": 2, "贰": 2, "貳": 2, "两": 2,
    "三": 3, "叁": 3, "參": 3,
    "四": 4, "肆": 4,
    "五": 5, "伍": 5,
    "六": 6, "陆": 6, "陸": 6,
    "七": 7, "柒": 7,
    "八": 8, "捌": 8,
    "九": 9, "玖": 9,
}

CN_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
CN_TENS_PREFIX = {"廿": 20, "卅": 30}

CN_CHARS = set(CN_DIGITS) | set(CN_UNITS) | set(CN_TENS_PREFIX)


def is_cn_number(text: str) -> bool:
    """整串都是中文数字字符时返回 True。"""
    return bool(text) and all(ch in CN_CHARS for ch in text)


def cn_to_int(text: str) -> int:
    """「贰拾捌」→ 28，「叁」→ 3，「十二」→ 12。

    遇到非中文数字字符直接抛 ``ValueError``，由调用方决定跳过。
    """
    s = text.strip().replace(" ", "").replace("\u3000", "")
    if not s:
        raise ValueError("空字符串不是中文数字")
    section = 0
    number = 0
    for ch in s:
        if ch in CN_TENS_PREFIX:
            number = CN_TENS_PREFIX[ch]
        elif ch in CN_DIGITS:
            number = CN_DIGITS[ch]
        elif ch in CN_UNITS:
            unit = CN_UNITS[ch]
            if number == 0:
                number = 1
            section += number * unit
            number = 0
        else:
            raise ValueError("不是中文数字: " + text)
    return section + number


def cn_digits_to_int(text: str) -> int:
    """按位读：仅当整串都是数字字符时使用，「贰零贰陆」→ 2026。"""
    s = text.strip()
    if not s or not all(ch in CN_DIGITS for ch in s):
        raise ValueError("不是逐位写法的中文数字: " + text)
    value = 0
    for ch in s:
        value = value * 10 + CN_DIGITS[ch]
    return value


def cn_year_to_int(text: str) -> int:
    """年份专用：四位逐位写法按位读，其余走普通中文数字规则。"""
    s = text.strip()
    if len(s) == 4 and all(ch in CN_DIGITS for ch in s):
        return cn_digits_to_int(s)
    return cn_to_int(s)
