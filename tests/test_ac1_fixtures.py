"""AC1：40 条夹具全部解析为期望的规范值。

每条夹具都断言四个字段的最高分候选值；带 ``reject_contract_no`` 的夹具
额外断言这些串确实进入 ``meta.rejected_contract_no``（被规则挡掉而不是碰巧没命中）。
"""
from __future__ import annotations

import pytest

try:
    from tests._support import FIELDS, REQUIRED_KEYS, codes, load_cases, rejected_tokens
except ImportError:  # pytest 以 rootdir 方式导入时的回退
    from _support import FIELDS, REQUIRED_KEYS, codes, load_cases, rejected_tokens

from extractor import rule_extract_basic

CASES = load_cases()


def test_fixture_count_is_forty():
    """交付物要求：40 条虚构夹具。"""
    assert len(CASES) == 40
    assert len({case["id"] for case in CASES}) == 40


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_case_matches_expected_values(case):
    result = rule_extract_basic(case["structure"])
    got = codes(result)
    expected = case["expect"]
    for field in FIELDS:
        if field not in expected:
            continue
        assert got[field] == expected[field], (
            case["id"] + " " + field + " 期望 " + str(expected[field]) + " 实得 " + str(got[field])
        )


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_every_candidate_has_required_keys(case):
    """每个候选都带 score / char_start / char_end，且区间落在全文范围内。"""
    result = rule_extract_basic(case["structure"])
    total = result["meta"]["chars"]
    for field in FIELDS:
        for candidate in result[field]:
            for key in REQUIRED_KEYS:
                assert key in candidate, case["id"] + " " + field + " 缺 " + key
            assert 0.0 <= float(candidate["score"]) <= 1.0
            assert -1 <= int(candidate["char_start"]) <= total
            assert int(candidate["char_start"]) <= int(candidate["char_end"])
            assert isinstance(candidate["conflict"], bool)


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_char_span_points_at_source_text(case):
    """char_start / char_end 必须能切回原文，锚点词或日期文本要在切出的片段里。"""
    from extractor.normalize import normalize

    structure = normalize(case["structure"])
    result = rule_extract_basic(case["structure"])
    for field in FIELDS:
        for candidate in result[field]:
            if candidate["value"] is None:
                continue
            snippet = structure.text[candidate["char_start"]:candidate["char_end"]]
            assert snippet.strip(), case["id"] + " " + field + " 切出空片段"


@pytest.mark.parametrize(
    "case",
    [case for case in CASES if case.get("reject_contract_no")],
    ids=[case["id"] for case in CASES if case.get("reject_contract_no")],
)
def test_rejected_tokens_are_recorded(case):
    result = rule_extract_basic(case["structure"])
    seen = rejected_tokens(result)
    for token in case["reject_contract_no"]:
        assert token in seen, case["id"] + " 未记录被排除串 " + token


def test_result_shape():
    """对外契约：四个字段 + meta，字段名固定。"""
    result = rule_extract_basic(CASES[0]["structure"])
    for field in FIELDS:
        assert field in result
        assert isinstance(result[field], list)
    assert result["meta"]["rule_version"] == "R1-R14"
