import asyncio
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Input

from smolreader.adding import Found
from smolreader.model import Site
from smolreader.tui.app import ReaderApp
from smolreader.tui.screens.add import AddScreen
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.widgets.lists import Articles, Sidebar
from tests.demo import NOW, DemoReader, write_home
from tests.tui.test_article import until


class SlowReader(DemoReader):
    def add(self, found: Found, name: str, tag: str) -> Site:
        self.gate.wait(5)
        return super().add(found, name, tag)


@pytest.fixture
def drive(tmp_path: Path) -> Callable[..., None]:
    write_home(tmp_path / "config", tmp_path / "data")

    async def run(steps: Callable[[Pilot, SlowReader], Awaitable[None]]) -> None:
        reader = SlowReader(tmp_path / "config", tmp_path / "data", lambda: NOW)
        reader.gate = threading.Event()
        app = ReaderApp(reader)
        async with app.run_test(size=(80, 24)) as pilot:
            await until(
                pilot, lambda: isinstance(app.screen, ListScreen) and bool(app.screen.query_one(Articles).items)
            )
            await pilot.press("a")
            await until(pilot, lambda: isinstance(app.screen, AddScreen))
            await steps(pilot, reader)

    return lambda steps: asyncio.run(run(steps))


def name(pilot: Pilot) -> str:
    return pilot.app.screen.query_one("#name", Input).value


def text(pilot: Pilot) -> str:
    return pilot.app.screen.query_one("#articles").render_line(0).text.strip()


def test_a_late_reply_after_escape_changes_nothing(drive):
    async def steps(pilot: Pilot, reader: SlowReader) -> None:
        await pilot.press(*"slow.example", "enter")
        assert text(pilot) == "Loading"
        await pilot.press("escape", "a", *"quiet.example")
        reader.gate.set()
        await pilot.pause(0.2)
        assert text(pilot) == ""

    drive(steps)


def test_a_late_reply_does_not_replace_a_newer_one(drive):
    async def steps(pilot: Pilot, reader: SlowReader) -> None:
        await pilot.press(*"slow.example", "enter", "ctrl+u", *"quiet.example", "enter")
        await until(pilot, lambda: name(pilot) == "The Quiet Garden")
        reader.gate.set()
        await pilot.pause(0.2)
        assert (name(pilot), text(pilot)) == ("The Quiet Garden", "What the frost left")

    drive(steps)


def test_another_address_removes_the_feed_from_the_screen(drive):
    async def steps(pilot: Pilot, reader: SlowReader) -> None:
        await pilot.press(*"quiet.example", "enter")
        await until(pilot, lambda: name(pilot) == "The Quiet Garden")
        await pilot.press("up", "x")
        assert text(pilot) == ""
        assert not pilot.app.screen.query_one("#name").region
        reader.gate.set()
        await pilot.press("enter")
        await until(pilot, lambda: text(pilot) == "HTTP 503")
        assert len(reader.sites) == 4

    drive(steps)


def test_keys_while_the_app_adds_the_site(drive):
    async def steps(pilot: Pilot, reader: SlowReader) -> None:
        await pilot.press(*"quiet.example", "enter")
        await until(pilot, lambda: name(pilot) == "The Quiet Garden")
        await pilot.press("enter", "enter", "tab", "escape")
        assert isinstance(pilot.app.screen, AddScreen)
        reader.gate.set()
        await until(pilot, lambda: isinstance(pilot.app.screen, ListScreen))
        sidebar = pilot.app.screen.query_one(Sidebar)
        await until(pilot, lambda: sidebar.current is not None and sidebar.current.name == "The Quiet Garden")
        assert [site.id for site in reader.sites][4:] == ["the-quiet-garden"]

    drive(steps)
