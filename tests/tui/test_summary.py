"""`t`, `T` and `Esc` in an article, with a fake Ollama server."""

import threading
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Input, TextArea

from smolreader.assist import AssistCall
from smolreader.model import Assist
from smolreader.tui.screens.article import ArticleScreen
from smolreader.tui.screens.summary import TagsScreen
from smolreader.tui.widgets.reading import ReadingView
from smolreader.tui.widgets.smol import Face
from tests.demo import ARTICLE, QUOTE, SUMMARY, add_notes
from tests.ollama import MODEL, FakeOllama, answer, closed_port_url, use_ollama
from tests.tui.conftest import until
from tests.tui.test_article import rows
from tests.tui.test_highlight import drag, find, keys, quotes

NEW = "One file is enough."
RUNNING = "Esc: stop summary  v: highlight  n: note  s: save  ?: help"
READING = "Esc: back  v: highlight  n: note  s: save  t: summary  ?: help"


@pytest.fixture(autouse=True)
def model(tmp_path: Path, ollama: FakeOllama) -> None:
    config = tmp_path / "config"
    config.mkdir()
    (tmp_path / "vault").mkdir()
    (config / "config.toml").write_text(f'vault = "{tmp_path}/vault"\n[mascot]\nanimate = false\n')
    use_ollama(config, ollama.url)
    ollama.lines = answer(NEW, ["sqlite", "queues"])


def said(pilot: Pilot) -> list[str]:
    return [notice.message for notice in pilot.app._notifications]


def shown(article: ReadingView) -> str:
    return "\n".join(rows(article))


def face(pilot: Pilot) -> str:
    return str(pilot.app.screen.query_one(Face).render())


async def summarise(pilot: Pilot) -> None:
    await pilot.press("t")
    await until(pilot, lambda: keys(pilot) != RUNNING)


def test_the_summary_shows_at_the_start(open_article, draft, ollama):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        assert keys(pilot) == READING
        ollama.gate.clear()
        await pilot.press("t")
        assert keys(pilot) == RUNNING
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘).")
        ollama.gate.set()
        await until(pilot, lambda: rows(article)[:4] == ["Summary", NEW, "", "Article"])
        assert keys(pilot) == READING
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘)▤")
        assert said(pilot) == []
        await pilot.press("G")
        assert rows(article)[-1] == "#sqlite #queues"
        assert draft().assist == Assist(NEW, ("sqlite", "queues"), MODEL)

    open_article(steps)


def test_the_text_does_not_move_when_you_read_further_down(open_article):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("j")
        before = rows(article)
        await summarise(pilot)
        assert rows(article) == before
        assert said(pilot) == ["Summary ready"]
        await pilot.press("g")
        assert rows(article)[1] == NEW

    open_article(steps)


@pytest.mark.parametrize(("summary", "ready"), [(NEW, []), (SUMMARY * 4, ["Summary ready"])])
def test_the_cursor_stays_on_its_sentence_and_in_view(open_article, ollama, summary, ready):
    """A long summary has no room above a cursor that is far down."""
    ollama.lines = answer(summary)

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await pilot.press("v", *["j"] * 9)
        assert article.cursor and article.scroll_offset.y == 0
        cursor = article.cursor
        await summarise(pilot)
        assert article.cursor == cursor
        first, last = article.rows_of(cursor.at)
        assert article.scroll_offset.y <= first and last < article.scroll_offset.y + article.size.height
        assert said(pilot) == ready
        assert (rows(article)[0] == "Summary") is not bool(ready)

    open_article(steps)


@pytest.mark.parametrize("text", ["I have shipped", "What broke first"])
def test_a_mouse_selection_stays_on_its_text(open_article, draft, text):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        x, y = find(article, text)
        await drag(pilot, article, (x, y), (x + len(text), y))
        await pilot.press("t")
        await until(pilot, lambda: NEW in shown(article))
        await pilot.press("h")
        assert quotes(draft().highlights) == [text]

    open_article(steps)


def test_a_second_summary_keeps_the_tags_that_you_edited(open_article, draft, ollama):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await summarise(pilot)
        await pilot.press("T", *", Dev/Tools #SQLITE", "enter")
        assert draft().assist == Assist(NEW, ("sqlite", "queues", "Dev/Tools"), MODEL)
        ollama.lines = answer("Another one.", ["other"])
        await summarise(pilot)
        assert rows(article)[1] == "Another one."
        assert draft().assist == Assist("Another one.", ("sqlite", "queues", "Dev/Tools"), MODEL)

        await pilot.press("T", "ctrl+u", "enter")
        assert draft().assist == Assist("Another one.", (), MODEL)
        await summarise(pilot)
        assert draft().assist == Assist("Another one.", ("other",), MODEL)

    open_article(steps)


def test_escape_stops_the_request_and_t_starts_a_new_one(open_article, draft, ollama):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.silent = True
        await pilot.press("t", "t")
        await until(pilot, ollama.waits.is_set)
        assert len(ollama.requests) == 1
        await pilot.press("escape")
        assert keys(pilot) == READING
        assert ollama.client_left.wait(1)
        ollama.silent = False
        await summarise(pilot)
        assert rows(article)[1] == NEW
        assert said(pilot) == []

    open_article(steps)


@pytest.mark.parametrize("again", [False, True])
def test_a_late_reply_after_escape_changes_nothing(open_article, draft, ollama, monkeypatch, again):
    """The reply can be complete before the cancel, and then nothing stops it."""
    monkeypatch.setattr(AssistCall, "cancel", lambda self: None)
    replies = threading.Semaphore(0)
    run = AssistCall.run

    def counted(call: AssistCall):
        result = run(call)
        replies.release()
        return result

    monkeypatch.setattr(AssistCall, "run", counted)

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.gate.clear()
        ollama.lines = answer("Late.", ["late"])
        await pilot.press("t")
        await until(pilot, lambda: len(ollama.requests) == 1)
        await pilot.press("escape")
        gate, ollama.gate = ollama.gate, threading.Event()
        if again:
            await pilot.press("t")
        gate.set()
        assert replies.acquire(timeout=5)
        await pilot.pause(0.1)
        assert keys(pilot) == (RUNNING if again else READING)
        assert "Late." not in shown(article)
        assert draft().assist is None
        ollama.gate.set()

    open_article(steps)


@pytest.mark.parametrize("leave", ["q", "ctrl+q"])
def test_the_request_stops_when_you_leave(open_article, draft, ollama, leave):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.silent = True
        await pilot.press("t")
        await until(pilot, ollama.waits.is_set)
        await pilot.press(leave)
        if leave == "q":
            await until(pilot, ollama.client_left.is_set)

    open_article(steps)
    assert ollama.client_left.wait(1)
    assert draft().assist is None


def test_escape_ends_one_thing_at_a_time(open_article, ollama):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.silent = True
        screen = pilot.app.screen
        await pilot.press("t", "n", "x", "tab", "v", "v")
        await drag(pilot, article, (0, 0), (10, 0))
        await pilot.press("escape")
        assert article.mode == "selecting"
        await pilot.press("escape")
        assert article.mode == "cursor"
        await pilot.press("escape")
        assert keys(pilot).startswith("Esc: close note")
        await pilot.press("escape")
        assert keys(pilot) == RUNNING
        await pilot.press("escape")
        assert keys(pilot) == READING and pilot.app.screen is screen
        await pilot.press("escape")
        await until(pilot, lambda: not isinstance(pilot.app.screen, ArticleScreen))

    open_article(steps)


@pytest.mark.parametrize(
    ("status", "error", "message"),
    [
        (400, "the prompt is longer than the context length", f"Too long for {MODEL}"),
        (404, f"model '{MODEL}' not found", f"No model {MODEL} in Ollama"),
        (500, "out of memory", f"Bad reply from {MODEL}"),
    ],
)
def test_a_failure_says_why_and_keeps_what_you_had(open_article, draft, ollama, tmp_path, status, error, message):
    add_notes(tmp_path / "data")
    ollama.status, ollama.lines = status, [{"error": error}]
    before = draft()

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await summarise(pilot)
        assert said(pilot) == [message]
        assert SUMMARY.split(".")[0] in " ".join(rows(article)[1:3])
        assert keys(pilot) == READING

    open_article(steps)
    assert draft() == before


def test_ollama_off_and_no_model(open_article, draft, tmp_path):
    config, url = tmp_path / "config" / "config.toml", closed_port_url()
    config.write_text(f'[ollama]\nmodel = "{MODEL}"\nurl = "{url}"\n')

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        await summarise(pilot)
        assert said(pilot) == [f"No reply from {url}"]
        config.write_text("[ollama]\n")
        await pilot.press("t")
        assert said(pilot)[1:] == [f"No model in {config}"]
        assert keys(pilot) == READING
        await pilot.press("T", *"SQLite", "enter", "G")
        assert rows(article)[-1] == "#SQLite"

    open_article(steps)
    assert draft().assist == Assist("", ("SQLite",), "")


def test_cancel_of_the_tags_changes_nothing(open_article, draft, tmp_path):
    add_notes(tmp_path / "data")
    before = draft()

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        for leave in ("escape", "enter"):
            await pilot.press("T")
            assert isinstance(pilot.app.screen, TagsScreen)
            assert pilot.app.screen.query_one(Input).value == "sqlite databases"
            await pilot.press(*([" ", "x"] if leave == "escape" else []), leave)
            assert isinstance(pilot.app.screen, ArticleScreen)

    open_article(steps)
    assert draft() == before


@pytest.mark.parametrize(("typed", "tags"), [("", ("sqlite", "queues")), ("mine", ("mine",))])
def test_a_reply_while_you_edit_the_tags(open_article, draft, ollama, typed, tags):
    """`Enter` with no change does not remove the tags that came while the line was open."""

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.gate.clear()
        await pilot.press("t", "T", *typed)
        ollama.gate.set()
        await until(pilot, lambda: NEW in shown(article))
        await pilot.press("enter")
        assert draft().assist == Assist(NEW, tags, MODEL)

    open_article(steps)


def test_what_you_write_while_it_runs_stays(open_article, draft, ollama):
    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.gate.clear()
        await pilot.press("t", "v", "j", "h", "escape", "n", *"Mine")
        ollama.gate.set()
        await until(pilot, lambda: NEW in shown(article))
        assert pilot.app.screen.query_one(TextArea).text == "Mine"
        await pilot.press("!", "escape")
        found = draft()
        assert (quotes(found.highlights), found.note, found.assist and found.assist.summary) == ([QUOTE], "Mine!", NEW)

    open_article(steps)


def test_smol_cheers_for_a_save_and_thinks_again(open_article, ollama, tmp_path, monkeypatch):
    monkeypatch.setattr("smolreader.tui.widgets.smol.CHEER_S", 0.5)

    async def steps(pilot: Pilot, article: ReadingView) -> None:
        ollama.gate.clear()
        await pilot.press("t", "s")
        await until(pilot, lambda: face(pilot) == "(^ᵕ^)✧")
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘).")
        await pilot.press("s")
        await until(pilot, lambda: face(pilot) == "(^ᵕ^)✧")
        ollama.gate.set()
        await until(pilot, lambda: face(pilot) == "(˘ᵕ˘)▤")
        await pilot.press("s")
        await until(pilot, lambda: "## Summary" in next(tmp_path.glob("vault/**/*.md")).read_text())

    open_article(steps)
    assert ARTICLE.split("\n")[0] in next(tmp_path.glob("vault/**/*.md")).read_text()
