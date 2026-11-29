"""输入形状与健壮性：结构不是固定一种写法。"""
from __future__ import annotations

import pytest

from extractor import rule_extract_basic
from extractor.normalize import normalize

PLAIN = "合同编号：RAW-2026-01\n服务期限自 2026 年 3 月 1 日起至 2026 年 8 月 31 日止。\n签订日期：2026 年 2 月 20 日"


def test_accepts_plain_string():
    result = rule_extract_basic(PLAIN)
    assert result["contract_no"][0]["value"] == "RAW-2026-01"
    assert result["sign_date"][0]["value"] == "2026-02-20"


def test_accepts_pages_with_strings():
    structure = {"pages": [{"page_no": 1, "blocks": ["合同编号：PAGE-2026-01", "签订日期：2026 年 2 月 20 日"]}]}
    assert rule_extract_basic(structure)["contract_no"][0]["value"] == "PAGE-2026-01"


def test_accepts_flat_block_list():
    structure = {"blocks": [{"type": "text", "text": "合同编号：FLAT-2026-01"}, {"type": "text", "text": "签订日期：2026 年 2 月 20 日"}]}
    assert rule_extract_basic(structure)["contract_no"][0]["value"] == "FLAT-2026-01"


def test_accepts_paragraphs_key():
    structure = {"paragraphs": [{"content": "合同编号：PARA-2026-01"}, {"content": "签订日期：2026 年 2 月 20 日"}]}
    assert rule_extract_basic(structure)["contract_no"][0]["value"] == "PARA-2026-01"


def test_accepts_plain_list():
    structure = ["合同编号：LIST-2026-01", "签订日期：2026 年 2 月 20 日"]
    assert rule_extract_basic(structure)["contract_no"][0]["value"] == "LIST-2026-01"


def test_empty_structure_raises():
    with pytest.raises(ValueError):
        rule_extract_basic({"pages": []})
    with pytest.raises(ValueError):
        rule_extract_basic("   ")


def test_limit_is_respected():
    structure = {"pages": [{"page_no": 1, "blocks": [{"type": "text", "text": "合同编号：A-2026-001"}, {"type": "text", "text": "编号：B-2026-002"}, {"type": "text", "text": "编号：C-2026-003"}]}]}
    result = rule_extract_basic(structure, limit=2)
    assert len(result["contract_no"]) <= 2
    with pytest.raises(ValueError):
        rule_extract_basic(structure, limit=0)


def test_page_numbers_preserved():
    structure = {
        "pages": [
            {"page_no": 1, "blocks": [{"type": "text", "text": "合同编号：PG-2026-01"}]},
            {"page_no": 5, "blocks": [{"type": "text", "text": "签订日期：2026 年 2 月 20 日"}]},
        ]
    }
    normalized = normalize(structure)
    result = rule_extract_basic(structure)
    assert result["contract_no"][0]["page_no"] == 1
    assert result["sign_date"][0]["page_no"] == 5
    assert normalized.page_at(result["sign_date"][0]["char_start"]) == 5


def test_no_candidate_fields_are_empty_lists():
    result = rule_extract_basic("本合同无编号，亦无日期约定。")
    assert result["contract_no"] == []
    assert result["sign_date"] == []
    assert result["service_start"] == []
    assert result["service_end"] == []
