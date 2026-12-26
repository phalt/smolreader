"""The article in the app, with a mouse and at more than one size."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from rich.color import Color
from textual.pilot import Pilot

from smolreader.api import Reader
from smolreader.tui.app import ReaderApp
from smolreader.tui.theme import colors
from smolreader.tui.widgets.article import ArticleView
from smolreader.tui.widgets.lists import Articles
from tests.demo import ARTICLE, NOW, QUOTE, add_notes, write_home

Drive = Callable[[Pilot, ArticleView], Awaitable[None]]


@pytest.fixture
def open_article(tmp_path: Path) -> Callable[[Drive], None]:
    write_home(tmp_path / "config", tmp_path / "data")

    async def drive(steps: Drive) -> None:
        app = ReaderApp(Reader(tmp_path / "config", tmp_path / "data", lambda: NOW))
        async with app.run_test(size=(80, 24)) as pilot:
            await until(pilot, lambda: len(app.screen.query_one(Articles).items) == 11)
            await pilot.press("down", "enter")
            await until(pilot, lambda: bool(app.screen.query(ArticleView)) and view(pilot).virtual_size.height > 20)
            await steps(pilot, view(pilot))

    return lambda steps: asyncio.run(drive(steps))


def view(pilot: Pilot) -> ArticleView:
    return pilot.app.screen.query_one(ArticleView)


async def until(pilot: Pilot, ready: Callable[[], bool]) -> None:
    for _ in range(200):
        await pilot.pause(0.02)
        if ready():
            return
    raise AssertionError("the screen did not change")


def rows(article: ArticleView) -> list[str]:
    return [article.render_line(y).text.rstrip() for y in range(article.size.height)]


def test_a_mouse_selection_gives_positions_in_the_block(open_article):
    async def steps(pilot: Pilot, article: ArticleView) -> None:
        assert rows(article)[:2] == [
            "I have shipped the same boring database for nine years. Writes from many",
            "machines are the real limit. Reads never were.",
        ]
        await pilot.mouse_down(article, offset=(3 + 56, 0))
        await pilot.hover(article, offset=(3 + 27, 1))
        await pilot.mouse_up(article, offset=(3 + 27, 1))
        await pilot.pause()
        selection = article.text_selection
        assert selection is not None
        assert selection.get_span(0) == (ARTICLE.index(QUOTE), ARTICLE.index(QUOTE) + len(QUOTE))
        assert pilot.app.screen.get_selected_text() == QUOTE
        assert selection.get_span(1) is None

    open_article(steps)


@pytest.mark.parametrize(
    ("start", "end", "selected"),
    [
        ((0, 0), (5, 2), ARTICLE.split("\n")[0]),
        ((0, 11), (70, 11), "One writer, many readers"),
        ((0, 11), (6, 12), "One writer, many readers\nBacku"),
    ],
)  # fmt: skip
def test_a_mouse_beside_the_text(open_article, start, end, selected):
    """From an empty row, a bullet and the space after a line."""

    async def steps(pilot: Pilot, article: ArticleView) -> None:
        x, y = start
        await pilot.mouse_down(article, offset=(3 + x, y))
        x, y = end
        await pilot.hover(article, offset=(3 + x, y))
        await pilot.mouse_up(article, offset=(3 + x, y))
        await pilot.pause()
        assert (pilot.app.screen.get_selected_text() or "").rstrip() == selected

    open_article(steps)


@pytest.mark.parametrize("width", [1, 4, 5, 29, 40])
def test_a_very_narrow_window(open_article, tmp_path, width):
    add_notes(tmp_path / "data")

    async def steps(pilot: Pilot, article: ArticleView) -> None:
        await pilot.press("j", "j")
        for size in (width, 80):
            await pilot.resize_terminal(size, 24)
            await pilot.pause()
        assert any(rows(article))

    open_article(steps)


def test_a_new_width_keeps_the_line_that_you_read(open_article):
    async def steps(pilot: Pilot, article: ArticleView) -> None:
        await pilot.press("j", "j", "j", "j")
        before = rows(article)[0]
        await pilot.resize_terminal(60, 24)
        await pilot.pause()
        assert before.split()[:3] == rows(article)[0].split()[:3]
        await pilot.resize_terminal(160, 200)
        await pilot.pause()
        assert article.scroll_offset.y == 0

    open_article(steps)


def test_notes_and_highlights_show(open_article, tmp_path):
    add_notes(tmp_path / "data")

    async def steps(pilot: Pilot, article: ArticleView) -> None:
        shown = "\n".join(rows(article))
        assert "▌ Steal this for the queue design." in shown
        assert shown.index("Summary") < shown.index("Most small services") < shown.index("Article\nI have shipped")
        assert pilot.app.screen.query_one("#notes").display
        y = next(y for y, line in enumerate(rows(article)) if "Writes from many" in line)
        marked = [s.text for s in article.render_line(y) if s.style and s.style.bgcolor == Color.parse(colors.bookmark)]
        assert "".join(marked) and "".join(marked) in QUOTE
        await pilot.press("G")
        assert rows(article)[-1] == "#sqlite #databases"

    open_article(steps)


def test_a_link_has_its_address(open_article):
    async def steps(pilot: Pilot, article: ArticleView) -> None:
        links = {s.text: s.style.link for y in range(20) for s in article.render_line(y) if s.style and s.style.link}
        assert links["backup script"] == "https://sqlite.example/backup"

    open_article(steps)
