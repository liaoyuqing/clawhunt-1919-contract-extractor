"""AC4：电话号码样式与纯日期不会被识别为合同编号。

除夹具里的反例外，另加一组直接调用判据函数的单元测试，
保证规则本身（而不只是某条夹具的运气）能挡住这些串。
"""
from __future__ import annotations

import pytest

from extractor import rule_extract_basic
from extractor.contract_no import classify, is_date_like, is_phone_like, is_pure_number

PHONE_TOKENS = [
    "13800138000",
    "138-0013-8000",
    "13900139000",
    "021-58881234",
    "0755-88889999",
    "400-820-8820",
    "800-810-1234",
]

DATE_TOKENS = [
    "2026-03-01",
    "2026/03/01",
    "2026.03.01",
    "20260301",
    "1999-12-31",
]


@pytest.mark.parametrize("token", PHONE_TOKENS)
def test_phone_tokens_are_rejected(token):
    assert is_phone_like(token) is True
    verdict = classify(token)
    assert verdict is not None
    assert verdict.reason in ("phone_like", "pure_number")


@pytest.mark.parametrize("text,token", [
    ("Contract No. HT-2026-0311 签订日期：2026-03-01", "HT-2026-0311"),
    ("contract no.: ab-2026-77 有效期一年", "AB-2026-77"),
    ("编号 crm/2026/0088，签订日 2026-03-02", "CRM/2026/0088"),
])
def test_lowercase_anchor_still_gets_uppercase_token(text, token):
    """锚点词大小写不敏感，但抽出的编号按需求一律大写，不会因小写锚点漏抽。"""
    structure = {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": text}]}]}
    items = rule_extract_basic(structure)["contract_no"]
    assert items and items[0]["value"] == token


@pytest.mark.parametrize("token", DATE_TOKENS)
def test_date_tokens_are_rejected(token):
    assert is_date_like(token) is True
    verdict = classify(token)
    assert verdict is not None
    assert verdict.reason == "pure_date"


@pytest.mark.parametrize("token", ["12345678", "20260301000123", "888888888"])
def test_pure_numbers_are_rejected(token):
    assert is_pure_number(token) is True
    verdict = classify(token)
    assert verdict is not None
    assert verdict.reason in ("pure_number", "pure_date")


@pytest.mark.parametrize(
    "token",
    ["MSP-2026-0001", "SA-2026-7781", "RES/2026/0042", "OPP2026ABCD8888", "CRM-2026-088", "DASH/2026/9"],
)
def test_real_contract_numbers_survive(token):
    assert classify(token) is None


def _doc(*lines):
    return {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": line} for line in lines]}]}


@pytest.mark.parametrize("token", ["13800138000", "021-58881234", "400-820-8820", "2026-03-01", "20260301000123"])
def test_anchor_followed_only_by_noise_yields_no_contract_no(token):
    """锚点后面只有电话/日期/纯数字时，contract_no 必须为空列表。"""
    result = rule_extract_basic(_doc("合同编号：" + token, "签订日期：2026 年 1 月 1 日"))
    assert result["contract_no"] == []
    assert token in [item["token"] for item in result["meta"]["rejected_contract_no"]]


@pytest.mark.parametrize("token", ["13800138000", "021-58881234", "2026-03-01"])
def test_noise_before_real_number_still_finds_real_one(token):
    result = rule_extract_basic(_doc("合同编号：" + token + "  编号：REAL-2026-77"))
    assert result["contract_no"][0]["value"] == "REAL-2026-77"


def test_rejection_records_reason():
    result = rule_extract_basic(_doc("合同编号：13800138000"))
    rejected = result["meta"]["rejected_contract_no"]
    assert rejected and rejected[0]["reason"] == "phone_like"


def test_contract_number_anchor_window_is_limited():
    """锚点之后 40 字符以外出现的串不算这个锚点的编号。"""
    filler = "本协议条款说明文字共计四十六个字符用于填充距离" * 2
    result = rule_extract_basic(_doc("合同编号：" + filler + " FAR-2026-99"))
    assert result["contract_no"] == []

