"""Splits an article into blocks. The only module that imports markdown-it-py."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from markdown_it import MarkdownIt

Kind = Literal["paragraph", "heading", "list", "quote", "table", "code", "rule", "html"]

_KINDS: dict[str, Kind] = {
    "paragraph_open": "paragraph",
    "heading_open": "heading",
    "bullet_list_open": "list",
    "ordered_list_open": "list",
    "blockquote_open": "quote",
    "table_open": "table",
    "fence": "code",
    "code_block": "code",
    "hr": "rule",
    "html_block": "html",
}
_PARSER = MarkdownIt("gfm-like", {"linkify": False})


@dataclass(frozen=True)
class Block:
    """`number` starts at 1. Saved highlights point at it. The block is `lines[start:end]` of the article."""

    number: int
    kind: Kind
    source: str
    start: int
    end: int


def to_blocks(markdown: str) -> list[Block]:
    """Some lines are in no block, for example `[^1]: https://x.example`. Keep them: insert text between the lines of
    the article, and do not join the blocks.
    """
    lines = markdown.split("\n")
    blocks = []
    for token in _PARSER.parse(markdown):
        if token.level or token.map is None or token.type not in _KINDS:
            continue
        start, end = token.map
        while end > start + 1 and not lines[end - 1].strip():
            end -= 1
        blocks.append(Block(len(blocks) + 1, _KINDS[token.type], "\n".join(lines[start:end]), start, end))
    return blocks


def adds_only_marks(source: str, marked: str) -> bool:
    """Whether the `==` marks in `marked` are all in plain text, and every link and style is still there."""
    return list(_pieces(source)) == [
        (kind, text.replace("==", "") if kind == "text" else text, attributes)
        for kind, text, attributes in _pieces(marked)
    ]


def _pieces(markdown: str) -> Iterator[tuple[str, str, dict[str, str | int | float]]]:
    for block in _PARSER.parse(markdown):
        if block.type != "inline":
            yield block.type, block.content, block.attrs
        for token in block.children or []:
            yield token.type, token.content, token.attrs
