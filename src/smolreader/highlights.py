"""What the keys do to the highlights of an article. Positions count in `Prose.text`."""

import re
import secrets
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from smolreader.model import Highlight
from smolreader.prose import Prose

# A sentence ends at a mark with a space after it, if the next letter is not small: "e.g. this" goes on.
_SENTENCE = re.compile(r"\S.*?(?:[.!?…]+[\"'”’)\]]*(?=\s+[^\sa-z])|[。！？]+[」』）]*|$)")
_WORD = re.compile(r"\S+")


@dataclass(frozen=True, order=True)
class Range:
    """A part of one block. It is never empty, and it has no space at its ends."""

    block: int
    start: int
    end: int


def trimmed(block: int, text: str, start: int, end: int) -> Range | None:
    part = text[start:end]
    start += len(part) - len(part.lstrip())
    end = start + len(part.strip())
    return Range(block, start, end) if start < end else None


def stops(prose: Prose) -> list[Range]:
    """Where the cursor stops: at each sentence, each row of a table, and once in a code block."""
    if not prose.number or not prose.text.strip():
        return []
    rows = [(line.cells[0][0], line.cells[-1][1]) for line in prose.lines if line.cells]
    if prose.kind == "code":
        rows = [(0, len(prose.text))]
    elif prose.kind != "table":
        rows = [match.span() for start, end in rows for match in _SENTENCE.finditer(prose.text, start, end)]
    return [found for start, end in rows if (found := trimmed(prose.number, prose.text, start, end))]


def with_word(text: str, selected: Range, by: int) -> Range:
    """The end moves by one word. The first word always stays."""
    ends = [word.end() for word in _WORD.finditer(text, selected.start)]
    if by > 0:
        end = next((end for end in ends if end > selected.end), selected.end)
    else:
        end = next((end for end in reversed(ends) if end < selected.end), selected.end)
    return replace(selected, end=end)


def in_order(highlights: Iterable[Highlight]) -> list[Highlight]:
    """The order of the text."""
    return sorted(highlights, key=lambda highlight: (highlight.block, highlight.start))


def touched(highlights: Iterable[Highlight], part: Range) -> list[Highlight]:
    return [h for h in highlights if h.block == part.block and h.start < part.end and part.start < h.end]


def around(highlights: Iterable[Highlight], part: Range) -> Highlight | None:
    """The highlight that has all of the part in it."""
    return next((h for h in touched(highlights, part) if h.start <= part.start and part.end <= h.end), None)


def without(highlights: Iterable[Highlight], gone: Iterable[Highlight]) -> tuple[Highlight, ...]:
    ids = {highlight.id for highlight in gone}
    return tuple(highlight for highlight in highlights if highlight.id not in ids)


def with_parts(
    highlights: Sequence[Highlight], parts: Iterable[Range], texts: Mapping[int, str]
) -> tuple[Highlight, ...]:
    """Two highlights never overlap: a part that touches others becomes one highlight with them, and it keeps their
    notes. It gets a new ID, because a saved file has the old quote.
    """
    found = tuple(highlights)
    for part in parts:
        if around(found, part):
            continue
        old = in_order(touched(found, part))
        start = min([part.start, *(highlight.start for highlight in old)])
        end = max([part.end, *(highlight.end for highlight in old)])
        note = "\n\n".join(highlight.note for highlight in old if highlight.note) or None
        new = Highlight(secrets.token_hex(4), part.block, start, end, texts[part.block][start:end], note)
        found = (*without(found, old), new)
    return found


def with_note(highlights: Iterable[Highlight], id: str, note: str) -> tuple[Highlight, ...]:
    """A note with no text is no note. The highlight stays."""
    return tuple(replace(h, note=note if note.strip() else None) if h.id == id else h for h in highlights)
