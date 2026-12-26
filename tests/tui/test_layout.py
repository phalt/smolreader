import time

import pytest
from rich.cells import cell_len

from smolreader.prose import to_prose
from smolreader.tui.layout import to_rows
from tests.demo import ARTICLE


def drawn(markdown: str, width: int) -> list[str]:
    [prose] = to_prose(markdown, "https://a.example/")
    lines = []
    for row in to_rows(prose, width):
        line = row.prefix
        for piece in row.pieces:
            line += " " * (piece.x - cell_len(line)) + prose.text[piece.start : piece.end]
        lines.append(line)
    return lines


@pytest.mark.parametrize(
    ("markdown", "width", "rows"),
    [
        ("one two three", 13, ["one two three"]),
        ("one two three", 12, ["one two", "three"]),
        ("abcdefgh ij", 3, ["abc", "def", "gh", "ij"]),
        ("a bcdefg", 3, ["a", "bcd", "efg"]),
        ("日本語です", 5, ["日本", "語で", "す"]),
        ("- one two", 6, ["• one", "  two"]),
        ("> one two", 6, ["│ one", "│ two"]),
        ("| A | Long |\n| - | - |\n| 1 | one two three |", 12, ["A  Long", "1  one two", "   three"]),
    ],
)
def test_wraps(markdown: str, width: int, rows: list[str]):
    assert drawn(markdown, width) == rows


@pytest.mark.parametrize("width", [20, 40, 76, 80])
def test_every_word_is_on_the_screen_and_no_row_is_too_wide(width: int):
    for prose in to_prose(ARTICLE, "https://a.example/"):
        rows = to_rows(prose, width)
        shown = "".join(prose.text[piece.start : piece.end] for row in rows for piece in row.pieces)
        assert sorted("".join(shown.split())) == sorted("".join(prose.text.split()))
        for row in rows:
            assert cell_len(row.prefix) <= width
            assert all(piece.x + cell_len(prose.text[piece.start : piece.end]) <= width for piece in row.pieces)


def test_a_very_long_word_is_not_slow():
    start = time.monotonic()
    assert len(drawn("x" * 200_000, 80)) == 2500
    assert time.monotonic() - start < 2


def test_a_table_with_more_columns_than_the_screen_has_cells_shows_one_cell_on_each_line():
    markdown = "|" + "word |" * 30 + "\n|" + " - |" * 30
    assert drawn(markdown, 20) == ["word", *["  word"] * 29]
