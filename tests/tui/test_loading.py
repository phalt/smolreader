import re
import threading
from collections.abc import Callable
from pathlib import Path
from queue import Queue

import pytest
from textual.pilot import Pilot

from smolreader.api import Reader
from smolreader.model import Article, NoArticle, Step
from smolreader.store.drafts import Drafts
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.widgets.reading import ReadingView
from tests.demo import STORIES, article
from tests.tui.conftest import until
from tests.tui.test_settings import shown

NEW = article(STORIES[2][1], STORIES[2][0])
SMOL = "▀"

Load = Queue[Step | Article | NoArticle]


@pytest.fixture
def load(monkeypatch: pytest.MonkeyPatch) -> Load:
    queue: Load = Queue()
    real = Reader.read

    def read(
        reader: Reader, url: str, cancel: threading.Event, step: Callable[[Step], None] = lambda step: None
    ) -> Article | NoArticle:
        if url != NEW.url:
            return real(reader, url, cancel, step)
        while not isinstance(found := queue.get(timeout=10), Article | NoArticle):
            step(found)
            queue.task_done()
        queue.task_done()
        return found

    monkeypatch.setattr(Reader, "read", read)
    return queue


async def open_new(pilot: Pilot) -> None:
    await pilot.press("escape", "up", "enter")


async def wait_for(pilot: Pilot, text: str) -> None:
    await until(pilot, lambda: text in shown(pilot))


def test_each_step_shows_and_then_the_article(open_article, load):
    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await open_new(pilot)
        load.put("getting")
        await wait_for(pilot, "Getting the page  0 s")
        assert "✓" not in shown(pilot)
        await wait_for(pilot, "Getting the page  1 s")
        load.put("reading")
        await wait_for(pilot, "Reading the article  0 s")
        assert "✓ Getting the page\n" in re.sub(" +\n", "\n", shown(pilot))
        assert SMOL in shown(pilot)
        load.put("reading")
        await wait_for(pilot, "Reading the article  1 s")
        assert shown(pilot).count("Reading the article") == 1
        load.put(NEW)
        await wait_for(pilot, "I have shipped")
        assert "Getting the page" not in shown(pilot)
        assert "Reading the article" not in shown(pilot)

    open_article(steps)


def test_a_failure_clears_the_steps_and_you_can_start_again(open_article, load):
    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await open_new(pilot)
        for step in ("getting", "reading"):
            load.put(step)
        await wait_for(pilot, "Reading the article")
        load.put(NoArticle("unreadable"))
        await wait_for(pilot, "Cannot read the page")
        assert "R: get again  o: browser" in shown(pilot)
        assert "Getting the page" not in shown(pilot)
        assert "Reading the article" not in shown(pilot)
        await pilot.press("R")
        load.put("getting")
        await wait_for(pilot, "Getting the page  0 s")
        assert "✓" not in shown(pilot)
        assert "Cannot read the page" not in shown(pilot)
        load.put(NEW)
        await wait_for(pilot, "I have shipped")

    open_article(steps)


@pytest.mark.parametrize("animate", [True, False])
def test_only_an_animated_spinner_moves(open_article, load, tmp_path: Path, animate: bool):
    (tmp_path / "config" / "config.toml").write_text(f"[mascot]\nanimate = {str(animate).lower()}\n")

    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await open_new(pilot)
        load.put("getting")
        await wait_for(pilot, "Getting the page")
        spinners = set()
        while "Getting the page  1 s" not in shown(pilot):
            spinners.update(re.findall("(.) Getting the page", shown(pilot)))
            await pilot.pause(0.02)
        assert (len(spinners) > 1) == animate
        load.put(NEW)
        await wait_for(pilot, "I have shipped")

    open_article(steps)


def test_a_stored_article_shows_no_step(open_article, monkeypatch: pytest.MonkeyPatch):
    gate, opened = threading.Event(), threading.Event()

    def slow(*_: object) -> None:
        opened.set()
        gate.wait(5)

    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await pilot.press("escape")
        monkeypatch.setattr(Drafts, "mark_opened", slow)
        await pilot.press("enter")
        await until(pilot, opened.is_set)
        await pilot.pause(0.3)
        assert [line.strip() for line in shown(pilot).split("\n")[1:-1] if line.strip()] == []
        gate.set()
        await wait_for(pilot, "I have shipped")

    open_article(steps)


@pytest.mark.parametrize("before", [[], ["getting"]])
def test_a_late_step_after_escape_does_nothing(open_article, load, before: list[Step]):
    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await open_new(pilot)
        for step in before:
            load.put(step)
            await wait_for(pilot, "Getting the page")
        await pilot.press("escape")
        load.put("reading")
        load.put(NoArticle("unreachable"))
        await until(pilot, lambda: not load.unfinished_tasks)
        await pilot.pause(0.2)
        assert isinstance(pilot.app.screen, ListScreen)
        assert "Reading the article" not in shown(pilot)

    open_article(steps)


def test_smol_leaves_when_the_window_is_too_small(open_article, load):
    async def steps(pilot: Pilot, _: ReadingView) -> None:
        await open_new(pilot)
        load.put("getting")
        await wait_for(pilot, "Getting the page")
        await until(pilot, lambda: SMOL in shown(pilot))
        for height, smol in ((12, False), (24, True)):
            await pilot.resize_terminal(80, height)
            await until(pilot, lambda smol=smol: (SMOL in shown(pilot)) == smol)
            assert "Getting the page" in shown(pilot)
        load.put(NEW)
        await wait_for(pilot, "I have shipped")

    open_article(steps)
