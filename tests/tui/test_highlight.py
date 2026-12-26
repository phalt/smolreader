"""Each highlight and note key in each state: no cursor, a cursor, a selection with keys, and a mouse selection."""

from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Static, TextArea

from smolreader.model import Highlight
from smolreader.store.drafts import Draft, Drafts
from smolreader.tui.screens.article import ArticleScreen
from smolreader.tui.screens.confirm import ConfirmScreen
from smolreader.tui.widgets.notes import NotesPanel
from smolreader.tui.widgets.reading import ReadingView
from smolreader.urls import url_key
from tests.demo import ARTICLE, QUOTE, STORIES, add_notes

FIRST = "I have shipped the same boring database for nine years."


@pytest.fixture
def draft(tmp_path: Path):
    def load() -> Draft:
        found = Drafts(tmp_path / "data").load(url_key(STORIES[0][1]))
        assert found
        return found

    return load


def at(article: ReadingView) -> str | None:
    """The text under the cursor."""
    cursor = article.cursor
    return article.text_of(cursor.at.block)[cursor.at.start : cursor.at.end] if cursor else None


def keys(pilot: Pilot) -> str:
    return str(pilot.app.screen.query_one("#keys", Static).render())


def quotes(highlights: tuple[Highlight, ...]) -> list[str]:
    return [highlight.quote for highlight in highlights]


async def drag(pilot: Pilot, article: ReadingView, start: tuple[int, int], end: tuple[int, int]) -> None:
    """The offsets are in the text."""
    await pilot.mouse_down(article, offset=(3 + start[0], start[1]))
    await pilot.hover(article, offset=(3 + end[0], end[1]))
    await pilot.mouse_up(article, offset=(3 + end[0], end[1]))
    await pilot.pause()


def find(article: ReadingView, text: str) -> tuple[int, int]:
    for y in range(article.size.height):
        if (x := article.render_line(y).text.find(text)) >= 0:
            return x, y
    raise AssertionError(f"{text!r} is not in view")


def test_the_cursor(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        assert keys(pilot).startswith("Esc: back  v: highlight")
        await pilot.press("w", "b")
        assert at(article) is None
        await pilot.press("v")
        assert at(article) == FIRST
        await pilot.press("k", "j")
        assert at(article) == QUOTE
        assert "h: highlight" in keys(pilot)
        await pilot.press("w", "b")
        assert at(article) == QUOTE
        await pilot.press("h")
        assert quotes(draft().highlights) == [QUOTE]
        assert "h: remove" in keys(pilot)
        await pilot.press("h")
        assert draft().highlights == ()
        await pilot.press("escape")
        assert at(article) is None
        await pilot.press("escape")
        assert not isinstance(pilot.app.screen, ArticleScreen)

    open_article(steps)


@pytest.mark.parametrize("key", ["h", "i"])
def test_h_and_i_with_nothing_chosen_show_the_cursor(open_article, draft, key):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press(key)
        assert at(article) == FIRST
        assert draft().highlights == ()

    open_article(steps)


def test_a_selection_with_keys(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "j", "v")
        assert keys(pilot).startswith("w b: word")
        await pilot.press("w", "w")
        assert at(article) == f"{QUOTE} Reads never"
        await pilot.press("escape")
        assert article.mode == "cursor"
        await pilot.press("v", "b", "h")
        assert article.mode == "cursor"
        assert quotes(draft().highlights) == [f"{QUOTE} Reads"]
        await pilot.press("j")
        assert at(article) == "Reads never were."
        await pilot.press("v", "h")
        assert quotes(draft().highlights) == [f"{QUOTE} Reads never were."]
        await pilot.press("j", "j")
        assert at(article) == "It starts with a power cut and ends with a very dull backup script."

    open_article(steps)


def test_only_the_cursor_keys_scroll(open_article):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("j")
        assert article.scroll_offset.y == 3
        top = article.render_line(0).text.split()[0]
        for key in ("v", "v", "w", "b", "h", "h", "escape", "v", "h", "i", "x", "escape", "n", "escape"):
            await pilot.press(key)
            assert top in article.render_line(0).text + article.render_line(1).text, key
        for _ in range(20):
            await pilot.press("j")
            assert article.cursor
            first, last = article.rows_of(article.cursor.at)
            assert article.scroll_offset.y <= first
            assert last < article.scroll_offset.y + article.size.height
        assert article.scroll_offset.y > 3

    open_article(steps)


def test_the_cursor_follows_when_you_scroll_away(open_article):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "space")
        top = article.scroll_offset.y
        assert top > 0
        assert article.cursor
        assert top <= article.rows_of(article.cursor.at)[0] < top + article.size.height
        await pilot.press("G")
        assert article.scroll_offset.y == article.max_scroll_y
        for _ in range(3):
            await pilot.press("pageup")
        assert article.scroll_offset.y == 0
        assert article.cursor
        assert article.rows_of(article.cursor.at)[0] < article.size.height

    open_article(steps)


@pytest.mark.parametrize(
    ("moves", "start", "end"),
    [
        (4, "It starts", "script."),  # Bold text, italic text and a link.
        (1, "Writes from", "limit."),  # A wrapped line.
    ],
)
def test_the_mouse_and_the_keys_give_the_same_highlight(open_article, draft, moves, start, end):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", *["j"] * moves, "h")
        [with_keys] = draft().highlights
        await pilot.press("h", "escape")
        assert draft().highlights == ()
        x, y = find(article, end)
        await drag(pilot, article, find(article, start), (x + len(end), y))
        assert keys(pilot).startswith("h: highlight  i: inline note")
        await pilot.press("h")
        [with_mouse] = draft().highlights
        assert (with_mouse.quote, with_mouse.block) == (with_keys.quote, with_keys.block)
        assert (with_mouse.start, with_mouse.end) == (with_keys.start, with_keys.end)
        assert article.mode == "reading"

    open_article(steps)


def test_escape_ends_a_mouse_selection_first(open_article):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await drag(pilot, article, (0, 0), (10, 0))
        await pilot.press("escape")
        assert article.mode == "reading"
        assert isinstance(pilot.app.screen, ArticleScreen)

    open_article(steps)


def test_an_inline_note_over_two_paragraphs(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await drag(pilot, article, find(article, "Reads never"), find(article, " It starts"))
        await pilot.press("i", *"Check", "escape")
        first, second = draft().highlights
        assert (first.quote, first.note) == ("Reads never were.", None)
        assert (second.quote, second.note) == ("This post is the long answer.", "Check")
        x, y = find(article, "▌ Check")
        assert (x, find(article, "backup script")[1]) == (0, y - 1)

    open_article(steps)


def test_an_inline_note_from_start_to_end(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "j", "i")
        assert f"Note: {QUOTE}" in str(pilot.app.screen.query_one("#label", Static).render())
        await pilot.press(*"Steal")
        await pilot.pause(0.4)
        assert [h.note for h in draft().highlights] == ["Steal"]
        await pilot.press("escape")
        assert at(article) == QUOTE
        await pilot.press("i", "!", "escape")
        assert [(h.quote, h.note) for h in draft().highlights] == [(QUOTE, "Steal!")]

        await pilot.press("h")
        assert isinstance(pilot.app.screen, ConfirmScreen)
        await pilot.press("escape")
        assert len(draft().highlights) == 1
        await pilot.press("i", "ctrl+u", "escape")
        assert [(h.quote, h.note) for h in draft().highlights] == [(QUOTE, None)]
        assert "▌" not in "".join(article.render_line(y).text for y in range(article.size.height))

        await pilot.press("i", "x", "escape", "h", "y")
        assert draft().highlights == ()

    open_article(steps)


@pytest.mark.parametrize("leave", ["ctrl+q", "q"])
def test_a_note_is_stored_when_you_leave_at_once(open_article, draft, leave):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("n", *"Hi", *(["tab"] if leave == "q" else []), leave)

    open_article(steps)
    assert draft().note == "Hi"


def test_the_general_note(open_article, draft, tmp_path):
    add_notes(tmp_path / "data")

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        panel = pilot.app.screen.query_one(NotesPanel)
        await pilot.press("n")
        assert panel.query_one(TextArea).text == "Same limit as our session files."
        assert panel.region.y >= article.region.bottom
        assert abs(panel.size.height - article.size.height) <= 2
        await pilot.press("enter", *"q s j", "tab")
        assert keys(pilot).startswith("Esc: close note")
        await pilot.press("j")
        assert article.scroll_offset.y == 3
        await pilot.press("v", "h", "escape")
        assert panel.writing
        await pilot.press("escape")
        assert not panel.writing
        assert draft().note == "Same limit as our session files.\nq s j"
        assert len(draft().highlights) == 2
        await pilot.resize_terminal(100, 30)
        await pilot.press("n")
        await pilot.pause()
        assert panel.region.x >= article.region.x + 60
        assert panel.region.y == article.region.y

    open_article(steps)


def test_a_highlight_that_takes_the_place_of_the_one_you_write_on(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "i", *"Keep me", "tab", "v", "w", "h")
        [highlight] = draft().highlights
        assert (highlight.quote, highlight.note) == (f"{FIRST} Writes", "Keep me")

    open_article(steps)


def test_a_full_disk_does_not_stop_the_app(open_article, monkeypatch):
    def full(*_: object) -> None:
        raise OSError("No space left on device")

    monkeypatch.setattr(Drafts, "save_highlights", full)

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", "h")
        assert any("Not stored: No space left" in n.message for n in pilot.app._notifications)

    open_article(steps)


def test_a_highlight_starts_and_ends_at_a_letter(open_article, draft):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await drag(pilot, article, (55, 0), find(article, " Reads never"))
        await pilot.press("h")
        [highlight] = draft().highlights
        assert highlight.quote == QUOTE
        assert (highlight.start, highlight.end) == (ARTICLE.index(QUOTE), ARTICLE.index(QUOTE) + len(QUOTE))

    open_article(steps)
