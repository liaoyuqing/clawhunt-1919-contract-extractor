"""合同字段规则抽取器（纯标准库，无第三方运行时依赖）。

对外唯一入口：``rule_extract_basic(structure)``。
"""
from __future__ import annotations

from .api import FIELDS, rule_extract_basic
from .normalize import Block, Structure, normalize

__all__ = ["rule_extract_basic", "normalize", "normalize_structure", "Structure", "Block", "FIELDS"]
__version__ = "1.0.0"
