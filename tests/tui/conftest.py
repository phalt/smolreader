import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from textual.pilot import Pilot

from smolreader.api import Reader
from smolreader.store.drafts import Draft, Drafts
from smolreader.tui.app import ReaderApp
from smolreader.tui.widgets.lists import Articles
from smolreader.tui.widgets.reading import ReadingView
from smolreader.urls import url_key
from tests.demo import NOW, STORIES, write_home

Drive = Callable[[Pilot, ReadingView], Awaitable[None]]


async def until(pilot: Pilot, ready: Callable[[], bool]) -> None:
    for _ in range(200):
        await pilot.pause(0.02)
        if ready():
            return
    raise AssertionError("the screen did not change")


@pytest.fixture
def open_article(tmp_path: Path) -> Callable[[Drive], None]:
    """Runs the steps in the app, with the first article open. It can run more than once with the same files."""
    write_home(tmp_path / "config", tmp_path / "data")

    async def drive(steps: Drive) -> None:
        app = ReaderApp(Reader(tmp_path / "config", tmp_path / "data", lambda: NOW))
        async with app.run_test(size=(80, 24)) as pilot:
            await until(pilot, lambda: len(app.screen.query_one(Articles).items) == 11)
            await pilot.press("down", "enter")
            await until(pilot, lambda: any(view.virtual_size.height > 20 for view in app.screen.query(ReadingView)))
            await steps(pilot, app.screen.query_one(ReadingView))

    return lambda steps: asyncio.run(drive(steps))


@pytest.fixture
def draft(tmp_path: Path) -> Callable[[], Draft]:
    def load() -> Draft:
        found = Drafts(tmp_path / "data").load(url_key(STORIES[0][1]))
        assert found
        return found

    return load
