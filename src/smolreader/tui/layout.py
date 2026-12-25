"""Wraps an article to the width of the screen. Each part of a row keeps its position in the text."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from rich.cells import cell_len

from smolreader.prose import Line, Prose

COLUMN_GAP = 2
MIN_COLUMN = 6
_WORD = re.compile(r"\S+")


@dataclass(frozen=True)
class Piece:
    """`text[start:end]`, at `x` cells from the left."""

    x: int
    start: int
    end: int


@dataclass(frozen=True)
class Row:
    prefix: str
    pieces: tuple[Piece, ...] = ()


def to_rows(prose: Prose, width: int) -> list[Row]:
    if prose.kind == "table":
        return _table(prose, width)
    return [row for line in prose.lines for row in _wrapped(prose.text, line, width)]


def wrap(text: str, start: int, end: int, width: int) -> list[tuple[int, int]]:
    """The space where a line wraps is in no part. A word that is too long goes on more than one line."""
    if cell_len(text[start:end]) <= width:
        return [(start, end)]
    parts = []
    line, last = start, start
    for word in _WORD.finditer(text, start, end):
        if last > line and _fits(text, line, word.end(), width) < word.end():
            parts.append((line, last))
            line = word.start()
        last = word.end()
        while (cut := _fits(text, line, last, width)) < last:
            parts.append((line, cut))
            line = cut
    return [*parts, (line, last)]


def _fits(text: str, start: int, end: int, width: int) -> int:
    """The end of the part that fits, at least one character. It never measures more than one row."""
    used, at = 0, start
    while at < end and used + (size := cell_len(text[at])) <= width:
        used += size
        at += 1
    return max(at, start + 1)


def _wrapped(text: str, line: Line, width: int) -> Iterator[Row]:
    x = cell_len(line.first)
    if not line.cells:
        yield Row(line.first)
    for start, end in line.cells:
        for number, part in enumerate(wrap(text, start, end, max(1, width - x))):
            yield Row(line.rest if number else line.first, (Piece(x, *part),))


def _table(prose: Prose, width: int) -> list[Row]:
    """A table with too many columns for the screen shows one cell on each line."""
    lines = [line for line in prose.lines if line.cells]
    sizes = [[cell_len(prose.text[start:end]) for start, end in line.cells] for line in lines]
    widths = _column_widths([max(column) for column in zip(*sizes, strict=False)], width)
    if sum(widths) + COLUMN_GAP * (len(widths) - 1) > width:
        return [row for line in lines for row in _stacked(prose.text, line, width)]
    rows = []
    for line in lines:
        columns = []
        x = 0
        for (start, end), size in zip(line.cells, widths, strict=False):
            columns.append([Piece(x, *part) for part in wrap(prose.text, start, end, size)])
            x += size + COLUMN_GAP
        height = max(len(column) for column in columns)
        rows += [Row("", tuple(column[y] for column in columns if y < len(column))) for y in range(height)]
    return rows


def _stacked(text: str, line: Line, width: int) -> Iterator[Row]:
    for number, cell in enumerate(line.cells):
        before = "  " if number else ""
        yield from _wrapped(text, Line((cell,), before, "  "), width)


def _column_widths(wanted: list[int], width: int) -> list[int]:
    """The widest columns get narrower until the table fits, or until each is as narrow as it can be."""
    widths = [max(1, size) for size in wanted]
    room = width - COLUMN_GAP * (len(widths) - 1)
    while sum(widths) > room and max(widths) > MIN_COLUMN:
        widest = max(widths)
        next_widest = max((size for size in widths if size < widest), default=MIN_COLUMN)
        at = [i for i, size in enumerate(widths) if size == widest]
        cut = min(widest - max(next_widest, MIN_COLUMN), -(-(sum(widths) - room) // len(at)))
        for i in at:
            widths[i] -= max(1, cut)
    return widths
