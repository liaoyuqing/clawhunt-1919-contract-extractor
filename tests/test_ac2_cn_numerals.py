"""AC2：中文大写日期「贰零贰陆年叁月壹日」解析为 2026-03-01。"""
from __future__ import annotations

import pytest

from extractor import rule_extract_basic
from extractor.cnnum import cn_digits_to_int, cn_to_int, cn_year_to_int, is_cn_number
from extractor.dates import find_dates


def test_ac2_literal_example():
    """验收原文里给出的那一个字符串。"""
    structure = {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": "签订日期：贰零贰陆年叁月壹日"}]}]}
    result = rule_extract_basic(structure)
    assert result["sign_date"][0]["value"] == "2026-03-01"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("贰零贰陆年叁月壹日", "2026-03-01"),
        ("二〇二六年十月八日", "2026-10-08"),
        ("贰零贰陆年拾贰月贰拾伍日", "2026-12-25"),
        ("二零二八年二月二十九日", "2028-02-29"),
        ("二〇二五年十二月三十一日", "2025-12-31"),
        ("2026 年 3 月 1 日", "2026-03-01"),
        ("2026年3月1日", "2026-03-01"),
        ("2026-03-01", "2026-03-01"),
        ("2026.3.1", "2026-03-01"),
        ("2026/3/1", "2026-03-01"),
    ],
)
def test_all_supported_date_styles(text, expected):
    spans = find_dates(text)
    assert len(spans) == 1
    assert spans[0].value.isoformat() == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("叁", 3),
        ("拾", 10),
        ("拾贰", 12),
        ("贰拾", 20),
        ("贰拾伍", 25),
        ("贰拾捌", 28),
        ("叁拾壹", 31),
        ("十二", 12),
        ("一", 1),
    ],
)
def test_cn_numerals(text, expected):
    assert cn_to_int(text) == expected


def test_cn_year_digits():
    assert cn_year_to_int("贰零贰陆") == 2026
    assert cn_year_to_int("二〇二六") == 2026
    assert cn_digits_to_int("叁") == 3
    assert is_cn_number("贰拾伍")
    assert not is_cn_number("2伍")


def test_invalid_cn_numerals_rejected():
    with pytest.raises(ValueError):
        cn_to_int("贰A")
    with pytest.raises(ValueError):
        cn_to_int("")


def test_invalid_dates_not_produced():
    """非法日期（2 月 30 日 / 13 月）不会产出候选。"""
    assert find_dates("2026 年 2 月 30 日") == []
    assert find_dates("贰零贰陆年拾叁月壹日") == []


def test_uppercase_date_inside_full_contract():
    """大写日期在完整合同里也走同一条规则。"""
    structure = {
        "pages": [
            {
                "page_no": 1,
                "blocks": [
                    {"type": "text", "text": "会员空间平台服务协议"},
                    {"type": "text", "text": "合同编号：CAP-2026-01"},
                    {"type": "text", "text": "服务期限自 2026 年 3 月 1 日起至 2026 年 8 月 31 日止。"},
                    {"type": "text", "text": "签订日期：贰零贰陆年叁月壹日"},
                ],
            }
        ]
    }
    result = rule_extract_basic(structure)
    assert result["sign_date"][0]["value"] == "2026-03-01"
    assert result["service_start"][0]["value"] == "2026-03-01"
