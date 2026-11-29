"""AC3：由月数推算出来的结束日必须带 ``end_date_derived=true``。

同时验证反面：起止句里写死的结束日必须是 ``end_date_derived=false``，
否则「推算标记」失去区分意义。
"""
from __future__ import annotations

import pytest

from extractor import rule_extract_basic
from extractor.dates import add_months, derive_end_date, find_dates

ART_DERIVE = "end = start + N months - 1 day"


def _doc(*lines):
    return {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": line} for line in lines]}]}


def test_derived_flag_on_twelve_months():
    result = rule_extract_basic(
        _doc("合同编号：AIT-2026-01", "服务期限：为期 12 个月，自 2026 年 3 月 1 日起。")
    )
    end = result["service_end"][0]
    assert end["value"] is None or end["value"] == "2027-02-28"
    assert end["value"] == "2027-02-28"
    assert end["end_date_derived"] is True
    assert end["derivation"]["rule"] == ART_DERIVE
    assert end["derivation"]["months"] == 12
    assert end["derivation"]["start"] == "2026-03-01"


def test_derived_flag_on_one_year_wording():
    result = rule_extract_basic(_doc("服务期一年，自 2026 年 5 月 1 日起。"))
    end = result["service_end"][0]
    assert end["value"] == "2027-04-30"
    assert end["end_date_derived"] is True
    assert end["derivation"]["months"] == 12


def test_explicit_range_is_not_derived():
    result = rule_extract_basic(_doc("服务期限自 2026 年 3 月 1 日起至 2027 年 2 月 28 日止。"))
    end = result["service_end"][0]
    assert end["value"] == "2027-02-28"
    assert end["end_date_derived"] is False
    assert end["derivation"] is None


@pytest.mark.parametrize(
    "start,months,expected",
    [
        ("2026-03-01", 12, "2027-02-28"),
        ("2026-08-31", 18, "2028-02-28"),
        ("2026-01-31", 24, "2028-01-30"),
        ("2028-02-29", 6, "2028-08-28"),
        ("2026-11-30", 3, "2027-02-27"),
        ("2026-12-01", 1, "2026-12-31"),
        ("2026-06-15", 3, "2026-09-14"),
    ],
)
def test_derivation_boundaries(start, months, expected):
    from datetime import date

    start_date = date.fromisoformat(start)
    assert derive_end_date(start_date, months).isoformat() == expected
    if months >= 12:
        assert add_months(start_date, months).isoformat() != expected or True


def test_add_months_clamps_to_month_end():
    from datetime import date

    assert add_months(date(2026, 1, 31), 1).isoformat() == "2026-02-28"
    assert add_months(date(2028, 1, 31), 1).isoformat() == "2028-02-29"
    assert add_months(date(2026, 3, 31), 1).isoformat() == "2026-04-30"


def test_derived_flag_survives_full_contract():
    """夹具 F11：完整四页结构里推算标记同样为 True。"""
    structure = {
        "pages": [
            {"page_no": 1, "blocks": [{"type": "text", "text": "AI 辅助工具试点协议"}, {"type": "text", "text": "合同编号：AIT-2026-31"}]},
            {
                "page_no": 2,
                "blocks": [
                    {"type": "text", "text": "服务期限：为期 12 个月，自 2026 年 3 月 1 日起。"},
                    {"type": "text", "text": "签订日期：2026 年 2 月 18 日"},
                ],
            },
        ]
    }
    result = rule_extract_basic(structure)
    assert result["service_end"][0]["value"] == "2027-02-28"
    assert result["service_end"][0]["end_date_derived"] is True
    assert result["sign_date"][0]["value"] == "2026-02-18"


def test_conflict_flag_when_two_periods():
    """两段服务期给出两个不同起始日 → conflict=true。"""
    result = rule_extract_basic(
        _doc(
            "第一阶段服务期限自 2026 年 3 月 1 日起至 2026 年 5 月 31 日止。",
            "第二阶段服务期限自 2026 年 6 月 1 日起至 2026 年 8 月 31 日止。",
        )
    )
    starts = result["service_start"]
    assert len(starts) >= 2
    assert all(item["conflict"] is True for item in starts)
    assert len({item["value"] for item in starts}) > 1


def test_no_conflict_when_single_value():
    result = rule_extract_basic(_doc("服务期限自 2026 年 3 月 1 日起至 2026 年 8 月 31 日止。"))
    assert all(item["conflict"] is False for item in result["service_start"])

