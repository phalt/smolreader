"""The list in the app, when the keys and the background work cross."""

import asyncio
import threading
from collections.abc import Awaitable, Callable
from dataclasses import replace
from pathlib import Path

import pytest
from rich.color import Color
from textual.pilot import Pilot

from smolreader.api import Reader
from smolreader.lists import ALL, Listing, Place
from smolreader.tui.app import ReaderApp
from smolreader.tui.screens.article import ArticleScreen
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.theme import colors
from smolreader.tui.widgets.lists import Articles
from smolreader.tui.widgets.smol import Smol
from tests.demo import NOW, STORIES, write_home
from tests.tui.test_article import until

SQLITE = STORIES[0][0]


class SlowReader(Reader):
    """`gate` holds each list back."""

    gate = threading.Event()

    def listing(self, place: Place) -> Listing:
        self.gate.wait(5)
        return super().listing(place)


@pytest.fixture
def drive(tmp_path: Path) -> Callable[..., None]:
    write_home(tmp_path / "config", tmp_path / "data")

    async def run(steps: Callable[[Pilot, ListScreen], Awaitable[None]], size: tuple[int, int]) -> None:
        reader = SlowReader(tmp_path / "config", tmp_path / "data", lambda: NOW)
        reader.gate.set()
        app = ReaderApp(reader)
        async with app.run_test(size=size) as pilot:
            await until(pilot, lambda: isinstance(app.screen, ListScreen) and len(articles(pilot).items) == 11)
            assert isinstance(app.screen, ListScreen)
            await steps(pilot, app.screen)

    return lambda steps, size=(80, 24): asyncio.run(run(steps, size))


def articles(pilot: Pilot) -> Articles:
    return pilot.app.screen.query_one(Articles)


def title(pilot: Pilot) -> str:
    current = articles(pilot).current
    return current.title if current else ""


def test_two_fast_enters_open_one_article(drive):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        await pilot.press("down")
        articles(pilot).action_choose()
        articles(pilot).action_choose()
        await until(pilot, lambda: isinstance(pilot.app.screen, ArticleScreen))
        await pilot.press("escape")
        await until(pilot, lambda: pilot.app.screen is screen)

    drive(steps)


def test_a_key_does_nothing_while_the_old_list_shows(drive):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        SlowReader.gate.clear()
        await pilot.press("left", "down", "right", "x", "enter")
        await pilot.pause(0.1)
        assert pilot.app.screen is screen
        SlowReader.gate.set()
        await until(pilot, lambda: len(articles(pilot).items) == 1)
        assert len(screen.reader.listing(ALL).entries) == 11

    drive(steps)


def test_the_cursor_stays_on_its_story_after_you_move_it(drive):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        listing = screen.listing
        new = replace(listing.entries[-1], key="new", title="New")
        more = replace(listing, entries=(new, *listing.entries))
        screen._loaded(ALL, more)
        assert title(pilot) == "New"
        await pilot.press("down", "up", "down", "down")
        assert title(pilot) == SQLITE
        screen._loaded(ALL, listing)
        assert title(pilot) == SQLITE
        await pilot.press("up")
        before = title(pilot)
        screen._loaded(ALL, more)
        assert title(pilot) == before != "New"

    drive(steps)


def test_find(drive):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        await pilot.press("slash", *"synth", "enter", "escape")
        assert title(pilot) == "Fixing a 40 year old synth"
        assert len(articles(pilot).items) == 11
        await pilot.press("slash", *"synth", "enter", "left", "down", "up", "slash", "a")
        await until(pilot, lambda: len(articles(pilot).items) == 10)
        assert screen.filter == "a"

    drive(steps)


def test_a_read_article_is_dim(drive):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        def colour(y: int) -> object:
            return next(s.style.color for s in articles(pilot).render_line(y) if s.style and s.text.strip())

        assert title(pilot) == "Writing a terminal emulator"
        assert colour(1) == Color.parse(colors.foreground)
        await pilot.press("down", "enter")
        await until(pilot, lambda: isinstance(pilot.app.screen, ArticleScreen) and bool(pilot.app.screen.page))
        await pilot.press("escape")
        await until(pilot, lambda: pilot.app.screen is screen and screen.listing.entries[1].opened)
        await pilot.press("up")
        assert colour(1) == Color.parse(colors.dim)

    drive(steps)


@pytest.mark.parametrize(("rows", "shown"), [(24, True), (18, False)])
def test_smol_hides_when_the_sites_need_its_rows(drive, rows, shown):
    async def steps(pilot: Pilot, screen: ListScreen) -> None:
        await until(pilot, lambda: screen.query_one(Smol).display is shown)

    drive(steps, (80, rows))
