import os
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from smolreader.api import Reader
from smolreader.lists import Entry
from smolreader.model import Assist, Highlight
from smolreader.store.drafts import Drafts, draft_id
from smolreader.store.events import EventLog
from smolreader.store.saves import Contents, SaveRecord, Saves
from smolreader.urls import url_key
from tests.demo import article

DAY = timedelta(days=1)
NOW = datetime(2026, 12, 26, 12, tzinfo=UTC)
FOUND = article("https://a.example/old")
KEY, OTHER = FOUND.key, url_key("https://b.example/other")


def reader(home: Path, now: datetime = NOW) -> Reader:
    return Reader(home / "config", home / "data", lambda: now)


def folder(home: Path) -> Path:
    return home / "data" / "drafts" / draft_id(KEY)


def age(home: Path, days: float) -> None:
    then = (NOW - days * DAY).timestamp()
    for path in folder(home).iterdir():
        os.utime(path, (then, then))


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """One draft with nothing in it, from 31 days ago."""
    Drafts(tmp_path / "data").save_article(FOUND, (), [KEY, OTHER])
    age(tmp_path, 31)
    return tmp_path


@pytest.mark.parametrize(("days", "stays"), [(29, True), (30 - 1 / 86400, True), (30, False), (31, False)])
def test_a_draft_goes_after_30_days(home: Path, days: float, stays: bool):
    age(home, days)
    reader(home).remove_old_drafts()
    assert folder(home).exists() is stays


def test_with_no_drafts_it_does_nothing(tmp_path: Path):
    reader(tmp_path).remove_old_drafts()
    assert list(tmp_path.iterdir()) == []


def open_row(reader: Reader) -> object:
    return reader.open(Entry(KEY, FOUND.url, FOUND.title, "", None, None, True, draft=KEY))


def read_other_address(reader: Reader) -> object:
    reader.events.same_as(OTHER, KEY, NOW)
    return reader.read("https://b.example/other")


@pytest.mark.parametrize("open_it", [open_row, read_other_address])
def test_the_days_count_from_the_last_time_that_you_opened_it(home: Path, open_it: Callable[[Reader], object]):
    assert open_it(reader(home, NOW - DAY)) == FOUND
    reader(home).remove_old_drafts()
    reader(home, NOW + 28 * DAY).remove_old_drafts()
    assert folder(home).exists()
    reader(home, NOW + 29 * DAY).remove_old_drafts()
    assert not folder(home).exists()


def write(name: str, text: str) -> Callable[[Path], object]:
    return lambda home: (folder(home) / name).write_text(text)


def mark(*marks: tuple[str, bool]) -> Callable[[Path], object]:
    def make(home: Path) -> None:
        for name, on in marks:
            EventLog(home / "data").mark("later", url_key(f"https://{name}"), on, NOW)

    return make


def later_as_one_story(home: Path) -> None:
    mark(("c.example/main", True))(home)
    EventLog(home / "data").same_as(OTHER, url_key("https://c.example/main"), NOW)


def save(home: Path) -> None:
    record = SaveRecord("save_started", KEY, home / "a.md", "", date(2026, 1, 1), "whole", Contents("", {}))
    Saves(home / "data").add(record)


def drafts(home: Path) -> Drafts:
    return Drafts(home / "data")


@pytest.mark.parametrize(
    ("change", "stays"),
    [
        (lambda home: drafts(home).save_highlights(KEY, [Highlight("a", 1, 0, 1, "I")]), True),
        (lambda home: drafts(home).save_highlights(KEY, []), False),
        (write("highlights.jsonl", '{"id": "a", "note": "Mine'), True),
        (write("highlights.jsonl", "\n \n"), False),
        (lambda home: drafts(home).save_note(KEY, "Mine"), True),
        (lambda home: drafts(home).save_note(KEY, " \n"), False),
        (lambda home: drafts(home).save_assist(KEY, Assist("Short.", (), "m")), True),
        (lambda home: drafts(home).save_assist(KEY, Assist("", ("sqlite",), "")), True),
        (lambda home: drafts(home).save_assist(KEY, Assist("", (), "")), False),
        (write("assist.json", '{"summary": "Mine'), True),
        (write("article.json", "{"), True),
        (write("article (copy).json", "{}"), True),
        (write(".note.md.swp", "Mine"), True),
        (write(".note.md.ab12cd_9", "a part"), False),
        (write(".DS_Store", ""), False),
        (save, True),
        (mark(("a.example/old", True)), True),
        (mark(("b.example/other", True)), True),
        (mark(("a.example/old", True), ("a.example/old", False)), False),
        (mark(("c.example/", True)), False),
        (later_as_one_story, True),
    ],
)
def test_what_keeps_a_draft(home: Path, change: Callable[[Path], object], stays: bool):
    change(home)
    age(home, 31)
    before = {path: path.read_bytes() for path in folder(home).iterdir()}
    reader(home).remove_old_drafts()
    after = {path: path.read_bytes() for path in folder(home).iterdir()} if folder(home).exists() else {}
    assert after == (before if stays else {})


def test_a_new_file_keeps_an_old_article(home: Path):
    drafts(home).save_highlights(KEY, [])
    os.utime(folder(home) / "highlights.jsonl", (NOW.timestamp(), NOW.timestamp()))
    reader(home).remove_old_drafts()
    assert folder(home).exists()


@pytest.mark.parametrize("deletes", [0, 1, 2])
def test_the_next_run_ends_what_a_crash_stopped(home: Path, monkeypatch: pytest.MonkeyPatch, deletes: int):
    drafts(home).save_note(KEY, "")
    age(home, 31)
    left = deletes

    def unlink(path: Path, missing_ok: bool = False) -> None:
        nonlocal left
        if not left:
            raise KeyboardInterrupt
        left -= 1
        os.unlink(path)

    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(Path, "rmdir", unlink)
    with pytest.raises(KeyboardInterrupt):
        reader(home).remove_old_drafts()
    monkeypatch.undo()
    assert (drafts(home).load(KEY) is None) is (deletes == 2)
    reader(home).remove_old_drafts()
    assert not folder(home).exists()


def test_other_folders_stay(home: Path):
    mine = folder(home).with_name("backup")
    folder(home).rename(mine)
    (mine.parent / "notes.txt").write_text("Mine")
    reader(home).remove_old_drafts()
    assert (mine / "article.json").exists()
