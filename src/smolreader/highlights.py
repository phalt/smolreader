"""What the keys do to the highlights of an article. Positions count in `Prose.text`."""

import re
import secrets
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace

from rich.cells import split_graphemes

from smolreader.model import Highlight
from smolreader.prose import Prose

# A sentence ends at a mark with a space after it, if the next letter is not small: "etc. this" goes on. The mark can
# have quotes, brackets and footnote numbers after it.
_END = re.compile(r"[.!?…]+[\"'”’)\]]*(?:\[\^[^\]\s]+\])*(?=\s+[^\sa-z])|[。！？]+[」』）]*")
# "Dr. Smith", "J. K. Rowling", "the U.S. Army", "e.g. SQLite".
_SHORT = re.compile(r"(?<!\w)(?:(?:[^\W\d_]\.)*[^\W\d_]|Dr|Mr|Mrs|Ms|Prof|St|Jr|Sr|vs|cf)\.$")
_SHORT_BEFORE_NUMBER = re.compile(r"(?<!\w)(?:Figs?|Nos?|Eq|Sec|Ch|Vol|pp?)\.$", re.IGNORECASE)
# Japanese and Chinese have no spaces, so each letter is a word.
_WORD = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]|[^\s\u3040-\u30ff\u3400-\u9fff]+")

NOT_FOUND = 0
"""The block of a highlight whose quote is not in the article. The blocks of an article start at 1."""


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


def whole_letters(text: str, start: int, end: int) -> tuple[int, int]:
    """The mouse can point into a letter that has more than one character, such as an emoji."""
    if text.isascii():
        return start, end
    letters, _ = split_graphemes(text)
    return (
        next((first for first, last, _ in letters if first < start < last), start),
        next((last for first, last, _ in letters if first < end < last), end),
    )


def _sentences(text: str, start: int, end: int) -> Iterator[tuple[int, int]]:
    for mark in _END.finditer(text, start, end):
        before = text[start : mark.end()]
        if _SHORT.search(before) or (_SHORT_BEFORE_NUMBER.search(before) and text[mark.end() :].lstrip()[0].isdigit()):
            continue
        yield start, mark.end()
        start = mark.end()
    yield start, end


def stops(prose: Prose) -> list[Range]:
    """Where the cursor stops: at each sentence, each row of a table, and once in a code block."""
    if not prose.number or not prose.text.strip():
        return []
    rows = [(line.cells[0][0], line.cells[-1][1]) for line in prose.lines if line.cells]
    if prose.kind == "code":
        rows = [(0, len(prose.text))]
    elif prose.kind != "table":
        rows = [sentence for start, end in rows for sentence in _sentences(prose.text, start, end)]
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
    """The order of the text, and then the ones that are not in it."""
    return sorted(highlights, key=lambda h: (h.block == NOT_FOUND, h.block, h.start))


def placed(highlights: Iterable[Highlight], texts: Mapping[int, str]) -> tuple[Highlight, ...]:
    """Puts each highlight on its quote, because the article can have a new text. `texts` has the text of each block.
    The ones that are on their quote stay, and each other one gets the nearest place that is free.
    """
    found = list(highlights)
    moved = [index for index, highlight in enumerate(found) if not _is_on_quote(highlight, texts)]
    taken = [highlight for index, highlight in enumerate(found) if index not in moved]
    for index in sorted(moved, key=lambda index: (found[index].block, found[index].start)):
        old = found[index]
        free = (part for part in _places(old, texts) if not touched(taken, part))
        part = next(free, Range(NOT_FOUND, old.start, old.end))
        found[index] = replace(old, block=part.block, start=part.start, end=part.end)
        taken.append(found[index])
    return tuple(found)


def _is_on_quote(highlight: Highlight, texts: Mapping[int, str]) -> bool:
    text = texts.get(highlight.block, "")
    return bool(highlight.quote) and text[highlight.start : highlight.end] == highlight.quote


def _places(highlight: Highlight, texts: Mapping[int, str]) -> Iterator[Range]:
    """Each place that has the quote, the nearest block first."""
    quote = highlight.quote
    for block in sorted(texts, key=lambda block: (abs(block - highlight.block), block)):
        start = texts[block].find(quote) if quote else -1
        while start >= 0:
            yield Range(block, start, start + len(quote))
            start = texts[block].find(quote, start + 1)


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
