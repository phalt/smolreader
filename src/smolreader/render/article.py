"""Puts your highlights and inline notes in the text of an article."""

import re
from collections import defaultdict
from collections.abc import Sequence

from smolreader.blocks import Block, adds_only_marks, to_blocks
from smolreader.model import Highlight

TITLE_LENGTH = 60

# A quote is plain text, so Obsidian must not read these as Markdown. A `#` can also make a tag.
_MARKDOWN = re.compile(r"([\\`*_\[\]<~$#]|==|^[>+-])")
_LIST_NUMBER = re.compile(r"^(\d+)([.)])")


# Marks, maths and wikilinks. A mark inside one of them breaks it.
_NO_MARKS = re.compile(r"==|\$(?=\S)[^$]*(?<=\S)\$(?!\d)|\$\$|\[\[")
_BARE_URL = re.compile(r"https?://[^\s<>]+")


def block_id(number: int) -> str:
    return f"b-{number}"


def in_text_order(highlights: Sequence[Highlight]) -> list[Highlight]:
    return sorted(highlights, key=lambda highlight: (highlight.block, highlight.start))


def one_line(quote: str) -> str:
    return _LIST_NUMBER.sub(r"\1\\\2", _MARKDOWN.sub(r"\\\1", " ".join(quote.split())))


def quoted(text: str) -> str:
    return "\n".join(f"> {line}".rstrip() for line in text.split("\n"))


def with_highlights(markdown: str, highlights: Sequence[Highlight]) -> str:
    """Only a block with a highlight changes."""
    by_block = defaultdict(list)
    for highlight in in_text_order(highlights):
        by_block[highlight.block].append(highlight)
    lines = markdown.split("\n")
    parts = []
    done = 0
    for block in to_blocks(markdown):
        if block.number not in by_block:
            continue
        parts += lines[done : block.start]
        parts += _annotated(block, by_block[block.number])
        done = block.end
        if done < len(lines) and lines[done].strip():
            parts.append("")
    return "\n".join(parts + lines[done:])


def _annotated(block: Block, highlights: Sequence[Highlight]) -> list[str]:
    source = _marked(block.source, [highlight.quote for highlight in highlights])
    link_target = f"^{block_id(block.number)}"
    match block.kind:
        case "paragraph" | "heading":
            parts = [f"{source.rstrip()} {link_target}"]
        case "quote":
            parts = [source, f"> {link_target}"]
        case _:
            parts = [source, "", link_target]
    for highlight in highlights:
        if highlight.note:
            parts += ["", f"> [!note] {_title(highlight.quote)}", quoted(highlight.note.strip())]
    return parts


def _title(quote: str) -> str:
    quote = " ".join(quote.split())
    return one_line(quote if len(quote) <= TITLE_LENGTH else quote[: TITLE_LENGTH - 1].rstrip() + "…")


def _marked(source: str, quotes: Sequence[str]) -> str:
    """Leaves out each mark that could change how the block looks."""
    if _NO_MARKS.search(source):
        return source
    spans: list[tuple[int, int]] = []
    marked = source
    for quote in quotes:
        quote = quote.strip()
        start = source.find(quote)
        end = start + len(quote)
        if not quote or "\n" in quote or start < 0 or source.find(quote, start + 1) >= 0:
            continue
        if any(start <= other_end and other_start <= end for other_start, other_end in spans):
            continue
        if any(url.start() < end and start < url.end() for url in _BARE_URL.finditer(source)):
            continue
        candidate = _with_marks(source, [*spans, (start, end)])
        if "===" not in candidate and adds_only_marks(source, candidate):
            spans.append((start, end))
            marked = candidate
    return marked


def _with_marks(source: str, spans: Sequence[tuple[int, int]]) -> str:
    for start, end in sorted(spans, reverse=True):
        source = f"{source[:start]}=={source[start:end]}=={source[end:]}"
    return source
