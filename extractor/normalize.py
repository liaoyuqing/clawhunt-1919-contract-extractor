"""把平台侧的「结构化合同文本」归一成带页码的文本块序列。

输入既可以是纯字符串，也可以是解析器给出的树形结构。支持的形状：

* ``str`` —— 整段文本；
* ``list`` —— 文本块或段落列表，元素可以是字符串或带 ``text`` 的字典；
* ``dict`` 含 ``pages`` —— 每页 ``{"page_no": 1, "blocks": [...]}``；
* ``dict`` 含 ``blocks`` / ``paragraphs`` / ``lines`` / ``sections`` / ``rows``；
* ``dict`` 只有 ``text`` / ``content`` / ``body``。

归一化结果里，``Structure.text`` 是全部块用换行连接后的全文，
``Structure.spans[i]`` 是第 i 块在全文中的字符区间，因此候选词可以给出
在全文坐标系下稳定可复核的 ``char_start`` / ``char_end``。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, List, Optional, Sequence, Tuple

_TEXT_KEYS = ("text", "content", "line", "value", "body", "raw", "plain")
_LIST_KEYS = ("pages", "blocks", "paragraphs", "lines", "sections", "rows", "items", "cells")
_PAGE_KEYS = ("page_no", "page", "page_index", "pageNum", "page_number")
_KIND_KEYS = ("type", "kind", "tag", "role")


@dataclass(frozen=True)
class Block:
    """一个文本块。``order`` 是它在全文中的序号。"""

    text: str
    page_no: int
    kind: str
    order: int


@dataclass(frozen=True)
class Structure:
    """归一化后的合同结构。"""

    blocks: Tuple[Block, ...]
    text: str
    spans: Tuple[Tuple[int, int], ...]

    def block_at(self, offset: int) -> Optional[Block]:
        for (start, end), block in zip(self.spans, self.blocks):
            if start <= offset < end:
                return block
        return None

    def line_at(self, offset: int) -> str:
        block = self.block_at(offset)
        return block.text if block is not None else ""

    def page_at(self, offset: int) -> int:
        block = self.block_at(offset)
        return block.page_no if block is not None else 0


def _text_of(node: Any) -> Optional[str]:
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        for key in _TEXT_KEYS:
            value = node.get(key)
            if isinstance(value, str) and value.strip():
                return value
    return None


def _page_of(node: Any, default: int) -> int:
    if isinstance(node, dict):
        for key in _PAGE_KEYS:
            value = node.get(key)
            if isinstance(value, bool):
                continue
            if isinstance(value, int) and value > 0:
                return value
    return default


def _kind_of(node: Any) -> str:
    if isinstance(node, dict):
        for key in _KIND_KEYS:
            value = node.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return "text"


def _push(text: str, page_no: int, kind: str, out: List[Tuple[str, int, str]]) -> None:
    if not isinstance(text, str):
        return
    cleaned = text.strip("\r\n")
    if not cleaned.strip():
        return
    out.append((cleaned, page_no, kind))


def _walk(node: Any, page_no: int, out: List[Tuple[str, int, str]], depth: int = 0) -> None:
    if depth > 8 or node is None:
        return
    if isinstance(node, str):
        _push(node, page_no, "text", out)
        return
    if isinstance(node, (list, tuple)):
        for child in node:
            _walk(child, page_no, out, depth + 1)
        return
    if not isinstance(node, dict):
        return
    current_page = _page_of(node, page_no)
    kind = _kind_of(node)
    inner_key = None
    inner: Optional[Sequence[Any]] = None
    for key in _LIST_KEYS:
        value = node.get(key)
        if isinstance(value, (list, tuple)) and len(value) > 0:
            inner_key = key
            inner = value
            break
    if inner is not None:
        for index, child in enumerate(inner):
            default = (index + 1) if inner_key == "pages" else current_page
            _walk(child, _page_of(child, default), out, depth + 1)
        own = _text_of(node)
        if own is not None:
            _push(own, current_page, kind, out)
        return
    own = _text_of(node)
    if own is not None:
        _push(own, current_page, kind, out)


def normalize(structure: Any) -> Structure:
    """把任意受支持的输入形状归一成 :class:`Structure`。"""
    out: List[Tuple[str, int, str]] = []
    if isinstance(structure, dict) and isinstance(structure.get("pages"), (list, tuple)):
        for index, page in enumerate(structure["pages"]):
            _walk(page, _page_of(page, index + 1), out)
    else:
        _walk(structure, 1, out)
    if not out:
        raise ValueError("structure 中没有可用文本")
    blocks = tuple(
        Block(text=text, page_no=page_no, kind=kind, order=index)
        for index, (text, page_no, kind) in enumerate(out)
    )
    parts: List[str] = []
    spans: List[Tuple[int, int]] = []
    cursor = 0
    for block in blocks:
        spans.append((cursor, cursor + len(block.text)))
        parts.append(block.text)
        cursor += len(block.text) + 1
    return Structure(blocks=blocks, text="\n".join(parts), spans=tuple(spans))


normalize_structure = normalize
