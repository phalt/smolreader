import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Static, TextArea

from smolreader.api import Reader
from smolreader.highlights import NOT_FOUND
from smolreader.model import Article, NoArticle
from smolreader.store.drafts import Draft, Drafts
from smolreader.tui.screens.article import ArticleScreen
from smolreader.tui.widgets.reading import ReadingView
from tests.demo import ARTICLE, QUOTE, add_notes, article
from tests.tui.conftest import until
from tests.tui.test_article import rows
from tests.tui.test_highlight import at, drag, find, keys, quotes
from tests.tui.test_summary import face, said

RUNNING = "Esc: stop  v: highlight  n: note  s: save  ?: help"
READING = "Esc: back  v: highlight  n: note  s: save  t: summary  ?: help"
UPDATE = "Update: we moved to two machines."
NEW = ARTICLE.replace("I have shipped", f"{UPDATE}\n\nI have shipped")
SHORT = "Prove that you are not a robot."
DOUBTFUL = f"R: replace  Esc: keep  {len(SHORT.split())} words, was {len(ARTICLE.split())}"


class Page:
    """What `R` gets, after `gate` opens."""

    def __init__(self) -> None:
        self.reply: Article | NoArticle = article(markdown=NEW)
        self.gate = threading.Event()
        self.gate.set()
        self.asked: list[threading.Event] = []
        self.ended = threading.Semaphore(0)

    def get_again(self, old: Article, cancel: threading.Event) -> Article | NoArticle:
        self.asked.append(cancel)
        reply, gate = self.reply, self.gate
        gate.wait(5)
        self.ended.release()
        return reply


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch) -> Page:
    page = Page()
    monkeypatch.setattr(Reader, "get_again", lambda self, old, cancel: page.get_again(old, cancel))
    return page


@pytest.fixture(autouse=True)
def still(tmp_path: Path) -> None:
    config = tmp_path / "config"
    config.mkdir()
    (config / "config.toml").write_text("[mascot]\nanimate = false\n")


async def again(pilot: Pilot) -> None:
    """Presses R and waits for what the app says about it."""
    before = len(said(pilot))
    await pilot.press("R")
    await until(pilot, lambda: keys(pilot) != RUNNING and (len(said(pilot)) > before or keys(pilot) == DOUBTFUL))


def panel(pilot: Pilot) -> str:
    return str(pilot.app.screen.query_one("#read", Static).render())


def test_the_new_text_replaces_the_old_one(open_article, draft, page, tmp_path):
    add_notes(tmp_path / "data")
    before = draft()

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.gate.clear()
        await pilot.press("R")
        assert keys(pilot) == RUNNING
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘).")
        await pilot.press("R", "t")
        assert len(page.asked) == 1 and said(pilot) == []
        page.gate.set()
        await until(pilot, lambda: UPDATE in "\n".join(rows(article)))
        assert said(pilot) == ["Updated"]
        assert keys(pilot) == READING
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘)▤")
        x, y = find(article, "▌ Steal this")
        assert "Reads never were." in article.render_line(y - 1).text

    open_article(steps)
    after = draft()
    [old], [new] = before.highlights, after.highlights
    assert new == replace(old, block=old.block + 1)
    assert after == replace(before, article=page.reply, highlights=(new,))


def test_no_change_and_a_page_that_gives_no_article(open_article, draft, page):
    before = draft()

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.reply = before.article
        await again(pilot)
        page.reply = NoArticle("blocked")
        await again(pilot)
        assert said(pilot) == ["No change", "Blocked"]
        assert keys(pilot) == READING
        assert rows(article)[0].startswith("I have shipped")

    open_article(steps)
    assert draft() == before


@pytest.mark.parametrize("start_again", [False, True])
def test_a_late_page_after_escape_changes_nothing(open_article, draft, page, start_again):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.gate.clear()
        await pilot.press("R")
        await until(pilot, lambda: len(page.asked) == 1)
        await pilot.press("escape")
        assert keys(pilot) == READING
        assert page.asked[0].is_set()
        gate, page.gate = page.gate, threading.Event()
        if start_again:
            await pilot.press("R")
        gate.set()
        assert page.ended.acquire(timeout=5)
        await pilot.pause(0.2)
        assert keys(pilot) == (RUNNING if start_again else READING)
        assert said(pilot) == []
        assert draft().article.markdown == ARTICLE
        page.gate.set()
        if start_again:
            await until(pilot, lambda: said(pilot) == ["Updated"])

    open_article(steps)


@pytest.mark.parametrize("leave", ["q", "ctrl+q"])
def test_a_late_page_after_you_leave_changes_nothing(open_article, draft, page, leave):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.gate.clear()
        await pilot.press("R")
        await until(pilot, lambda: len(page.asked) == 1)
        await pilot.press(leave)
        page.gate.set()
        assert page.ended.acquire(timeout=5)
        await pilot.pause(0.2)
        assert said(pilot) == []

    open_article(steps)
    assert page.asked[0].is_set()
    assert draft().article.markdown == ARTICLE


def test_a_page_that_can_be_another_one_waits_for_you(open_article, draft, page):
    before = draft()
    page.reply = article(markdown=SHORT)

    async def steps(pilot: Pilot, view: ReadingView) -> None:
        await again(pilot)
        assert keys(pilot) == DOUBTFUL
        await pilot.press("t")
        assert keys(pilot) == DOUBTFUL and said(pilot) == []
        await pilot.press("escape")
        assert keys(pilot) == READING
        assert isinstance(pilot.app.screen, ArticleScreen)
        assert draft() == before

        await again(pilot)
        await pilot.press("v", "R")
        assert rows(view)[0] == SHORT
        assert said(pilot) == ["Updated"]
        assert keys(pilot) == READING
        assert draft().article == page.reply
        assert len(page.asked) == 2

    open_article(steps)


def test_a_new_title_in_a_narrow_window(open_article, page):
    page.reply = article(title="A bot check with a [long] {title} " * 4)

    async def steps(pilot: Pilot, view: ReadingView) -> None:
        await pilot.press("R")
        await until(pilot, lambda: keys(pilot).startswith("R: replace  Esc: keep  A bot check with a [long] {title}"))
        line = pilot.app.screen.query_one("#keys", Static).render_line(0).text
        assert line.endswith("…") and len(line) == 70

    open_article(steps)


def test_the_app_says_it_when_the_footer_has_no_room(open_article, page):
    page.reply = article(markdown=SHORT)

    async def steps(pilot: Pilot, view: ReadingView) -> None:
        await pilot.press("v", "R")
        await until(pilot, lambda: said(pilot) == [f"New text: {DOUBTFUL.partition('keep  ')[2]}"])
        assert keys(pilot).startswith("j k: sentence")
        await pilot.press("escape")
        assert keys(pilot) == DOUBTFUL

    open_article(steps)


def test_what_you_write_while_it_runs_stays(open_article, draft, page):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.gate.clear()
        await pilot.press("R", "v", "j", "h", "escape", "n", *"Mine")
        page.gate.set()
        await until(pilot, lambda: draft().article == page.reply)
        assert draft().note == "Mine"
        await pilot.press("!", "R", "escape")
        assert keys(pilot) == READING

    open_article(steps)
    found = draft()
    assert (found.note, quotes(found.highlights), found.highlights[0].block) == ("Mine!R", [QUOTE], 2)


def test_a_note_on_a_highlight_that_moves(open_article, draft, page):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        page.gate.clear()
        await pilot.press("R", "v", "j", "i", *"Mi")
        page.gate.set()
        await until(pilot, lambda: draft().article == page.reply)
        assert pilot.app.screen.query_one(TextArea).text == "Mi"
        await pilot.press(*"ne", "escape")

    open_article(steps)
    [found] = draft().highlights
    assert (found.quote, found.note, found.block) == (QUOTE, "Mine", 2)


def test_a_quote_that_is_not_in_the_new_text(open_article, draft, page, tmp_path):
    add_notes(tmp_path / "data")
    [before] = draft().highlights

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "h", "escape")
        page.reply = replace(page.reply, markdown=ARTICLE.replace(QUOTE, "I had no limit."))
        await again(pilot)
        assert said(pilot) == ["Updated, 1 highlight not found"]
        assert panel(pilot).endswith(
            "Highlights 1\nI have shipped the same boring database for nine years.\n\n"
            f"Not found 1\n{QUOTE}\n▌ Steal this for the queue design."
        )
        assert "▌" not in "\n".join(rows(article))
        assert [h.block for h in draft().highlights] == [NOT_FOUND, 1]

        page.reply = replace(page.reply, markdown=ARTICLE.replace("I have shipped the same", "I had the same"))
        await again(pilot)
        assert said(pilot)[-1] == "Updated, 1 highlight not found"
        assert replace(before, start=47, end=92) in draft().highlights
        find(article, "▌ Steal this")

        page.reply = replace(page.reply, markdown="A robot. " * 200)
        await again(pilot)
        assert said(pilot)[-1] == "Updated, 2 highlights not found"
        assert "Highlights" not in panel(pilot)

    open_article(steps)


def test_you_stay_at_the_text_that_you_read(open_article, page):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("j", "j")
        before = rows(article)
        await again(pilot)
        assert rows(article) == before

    open_article(steps)


@pytest.mark.parametrize("last", [False, True])
def test_the_text_that_you_read_is_gone(open_article, page, last):
    page.reply = article(markdown="One line of many words. " * 100 + "\n\nThe end.")

    async def steps(pilot: Pilot, view: ReadingView) -> None:
        await pilot.press("G")
        if last:
            await pilot.resize_terminal(60, 24)
            await pilot.pause()
        await pilot.press("v")
        assert at(view)
        await again(pilot)
        assert view.mode == "reading"
        assert "The end." in rows(view)
        await pilot.press("g", "G", "v", "escape")
        await pilot.resize_terminal(100, 24)
        await pilot.pause()
        assert "The end." in rows(view)

    open_article(steps)


def test_a_mouse_selection_ends(open_article, draft, page):
    page.reply = article(markdown="One line of many words. " * 100)

    async def steps(pilot: Pilot, view: ReadingView) -> None:
        x, y = find(view, "What broke first")
        await drag(pilot, view, (x, y), (x + 5, y))
        await again(pilot)
        assert view.mode == "reading"
        assert keys(pilot) == READING
        await pilot.press("v", "h")
        assert quotes(draft().highlights) == ["One line of many words."]

    open_article(steps)


def test_a_full_disk_keeps_the_old_text(open_article, draft, page, monkeypatch):
    def full(*_: object) -> None:
        raise OSError("No space left on device")

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        monkeypatch.setattr(Drafts, "save_article", full)
        await again(pilot)
        assert said(pilot) == ["Not stored: No space left on device"]
        assert rows(article)[0].startswith("I have shipped")

    open_article(steps)


def test_a_page_that_the_app_could_not_read(
    open_article: Callable, draft: Callable[[], Draft], monkeypatch: pytest.MonkeyPatch
):
    found: list[Article | NoArticle] = [NoArticle("blocked"), NoArticle("unreachable"), draft().article]
    asked: list[object] = []
    gate = threading.Event()
    gate.set()

    def reply(reader: Reader, *_: object) -> Article | NoArticle:
        asked.append(reader)
        gate.wait(5)
        return found.pop(0)

    def message(pilot: Pilot) -> str:
        return str(pilot.app.screen.query_one("#message", Static).render())

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("escape")
        monkeypatch.setattr(Reader, "open", reply)
        await pilot.press("enter")
        await until(pilot, lambda: message(pilot) == "Blocked\n\nR: get again  o: browser")
        gate.clear()
        await pilot.press("R", "R")
        assert not pilot.app.screen.query_one("#message").display
        gate.set()
        await until(pilot, lambda: message(pilot).startswith("No reply"))
        assert len(asked) == 2
        await pilot.press("R")
        await until(pilot, lambda: rows(pilot.app.screen.query_one(ReadingView))[0].startswith("I have shipped"))
        assert not pilot.app.screen.query_one("#message").display

    open_article(steps)
