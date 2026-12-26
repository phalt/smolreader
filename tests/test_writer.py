"""Saves to a real folder. The crash tests kill a real process before each line of the code that writes."""

import json
import os
import sys
import threading
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from itertools import count
from pathlib import Path
from types import FrameType
from typing import TYPE_CHECKING

import pytest

from smolreader import writer
from smolreader.config.file import ConfigError
from smolreader.model import Article, Assist, Highlight, UrlKey
from smolreader.store import files
from smolreader.store.drafts import Draft
from smolreader.store.saves import Saves
from smolreader.writer import Writer, file_name

if TYPE_CHECKING:
    from _typeshed import TraceFunction

DAY_1, DAY_2, DAY_3 = date(2026, 12, 24), date(2026, 12, 26), date(2026, 12, 27)
TEXT = "Writes from many machines are the real limit.\n\nOne file that you can copy."
ARTICLE = Article(UrlKey("a.example/enough"), "https://a.example/enough", "SQLite: enough?", None, None, TEXT, 60)
OTHER = replace(ARTICLE, key=UrlKey("b.example/enough"), url="https://b.example/enough", markdown="Other text.")
LIMIT = Highlight("h1", 1, 0, 6, "Writes", "Steal this.")
COPY = Highlight("h2", 2, 0, 8, "One file", "Try a copy.")
FIRST = Draft(ARTICLE, highlights=(LIMIT,), note="General note.")
SECOND = replace(FIRST, highlights=(LIMIT, COPY))
SUMMARISED = replace(FIRST, assist=Assist("One file is enough.", ("sqlite", "Queues"), "gemma4:e4b"))
MINE = b"\nMy own words.\n"


class Home:
    """A vault and a data folder."""

    def __init__(self, root: Path) -> None:
        self.data = root / "data"
        self.vault = root / "vault"
        self.reading = self.vault / "Reading"
        self.vault.mkdir(parents=True)

    def save(self, draft: Draft, day: date = DAY_1) -> Path:
        return Writer(Saves(self.data), self.vault, "Reading", Path("/no-templates")).save(draft, day)

    def files(self) -> list[Path]:
        """All files in the vault, hidden ones too."""
        return [path for path in self.vault.rglob("*") if path.is_file()]


@pytest.fixture
def home(tmp_path: Path) -> Home:
    return Home(tmp_path)


def edit(path: Path) -> bytes:
    path.write_bytes(path.read_bytes() + MINE)
    return path.read_bytes()


def test_the_first_save_makes_one_file(home):
    path = home.save(FIRST)
    assert path == home.reading / "2026-12-24 SQLite enough.md"
    assert home.files() == [path]
    text = path.read_text()
    assert "saved: 2026-12-24" in text and "One file that you can copy." in text and "> Steal this." in text


def test_a_second_save_puts_a_new_note_in_its_place(home):
    path = home.save(FIRST)
    assert home.save(SECOND, DAY_2) == path
    assert home.files() == [path]
    text = path.read_text()
    assert text.endswith("==One file== that you can copy. ^b-2\n\n> [!note] One file\n> Try a copy.\n")
    assert "saved: 2026-12-24" in text and "2026-12-26" not in text


def test_a_rewrite_replaces_the_file_in_one_step(home):
    path = home.save(FIRST)
    before = path.read_bytes()
    with path.open("rb") as old_file:
        home.save(SECOND)
        assert old_file.read() == before
    assert path.read_bytes() != before


def test_a_save_with_no_change_writes_nothing(home):
    path = home.save(FIRST)
    edited = home.save(replace(FIRST, article=OTHER))
    edit(edited)
    before = [(file.read_bytes(), file.stat().st_mtime_ns, file.stat().st_ino) for file in (path, edited)]
    records = (home.data / "saves.jsonl").read_bytes()
    home.save(FIRST, DAY_2)
    home.save(replace(FIRST, article=OTHER), DAY_2)
    assert [(file.read_bytes(), file.stat().st_mtime_ns, file.stat().st_ino) for file in (path, edited)] == before
    assert (home.data / "saves.jsonl").read_bytes() == records


def test_one_changed_byte_makes_the_next_save_add_a_section(home):
    path = home.save(FIRST)
    path.write_bytes(path.read_bytes().replace(b"real limit", b"real Limit"))
    edited = path.read_bytes()
    assert home.save(SECOND, DAY_2) == path
    assert path.read_bytes() == edited + (
        b"\n## Added 2026-12-26\n\n### Highlights\n\n- One file\n\t- Note: Try a copy.\n"
    )


def test_a_second_section_has_only_what_is_new(home):
    path = home.save(FIRST)
    path.write_bytes(path.read_bytes() + b"No newline at the end")
    home.save(SECOND, DAY_2)
    after_first = path.read_bytes()
    changed = replace(SECOND, highlights=(replace(LIMIT, note="Steal it now."), COPY), note="Another note.")
    home.save(changed, DAY_3)
    assert path.read_bytes() == after_first + (
        b"\n## Added 2026-12-27\n\n### Notes\n\nAnother note.\n\n### Highlights\n\n- Writes\n\t- Note: Steal it now.\n"
    )
    assert b"end\n\n## Added 2026-12-26" in after_first


def test_a_note_that_you_deleted_adds_nothing(home):
    path = home.save(SECOND)
    edited = edit(path)
    home.save(replace(SECOND, highlights=(replace(LIMIT, note=None),), note=""), DAY_2)
    assert path.read_bytes() == edited


def test_a_summary_goes_in_its_place_in_a_file_that_you_did_not_edit(home):
    path = home.save(FIRST)
    assert home.save(SUMMARISED, DAY_2) == path
    text = path.read_text()
    assert '\ntags: ["sqlite", "Queues"]\n' in text and "## Added" not in text
    assert "\n## Summary\n\n> Written by gemma4:e4b. One file is enough.\n\n## Notes\n" in text


def test_after_an_edit_a_new_summary_and_new_tags_go_in_a_section_once(home):
    path = home.save(FIRST)
    edited = edit(path)
    home.save(SUMMARISED, DAY_2)
    added = edited + (
        b"\n## Added 2026-12-26\n\n### Summary\n\n> Written by gemma4:e4b. One file is enough.\n"
        b"\n### Tags\n\n#sqlite #Queues\n"
    )
    assert path.read_bytes() == added
    home.save(SUMMARISED, DAY_3)
    assert path.read_bytes() == added

    changed = replace(SUMMARISED, assist=Assist("One file is enough.", ("SQLite", "limits"), "gemma3:12b"))
    home.save(changed, DAY_3)
    added += b"\n## Added 2026-12-27\n\n### Tags\n\n#limits\n"
    assert path.read_bytes() == added
    for draft in (changed, SUMMARISED, FIRST):
        home.save(draft, DAY_3)
        assert path.read_bytes() == added, "a tag or a summary that you removed adds nothing"
    home.save(replace(SUMMARISED, assist=Assist("Two files.", (), "gemma3:12b")), DAY_3)
    assert path.read_bytes() == added + (
        b"\n## Added 2026-12-27\n\n### Summary\n\n> Written by gemma3:12b. Two files.\n"
    )


@pytest.mark.parametrize("edited", [False, True])
def test_a_save_from_before_the_summary_still_works(home, edited):
    path = home.save(FIRST)
    log = home.data / "saves.jsonl"
    records = [json.loads(line) for line in log.read_text().splitlines()]
    for record in records:
        del record["contents"]["summary"], record["contents"]["tags"]
    log.write_text("".join(f"{json.dumps(record)}\n" for record in records))
    if edited:
        edit(path)
    before = path.read_bytes()
    assert home.save(FIRST, DAY_2) == path
    assert path.read_bytes() == before
    assert home.save(SUMMARISED, DAY_2) == path
    text = path.read_text()
    assert text.count("One file is enough.") == 1 and text.count("Steal this.") == before.count(b"Steal this.")
    assert ("## Added 2026-12-26" in text) is edited


@pytest.mark.parametrize("move", [Path.unlink, lambda path: path.rename(path.parent.parent / "Moved.md")])
def test_a_file_that_you_moved_or_deleted_gets_a_new_one(home, move):
    path = home.save(FIRST)
    move(path)
    new = home.save(FIRST, DAY_2)
    assert new == home.reading / "2026-12-26 SQLite enough.md"
    assert "Steal this." in new.read_text()


def test_a_file_that_you_moved_back_is_used_again(home):
    path = home.save(FIRST)
    away = path.rename(home.vault / "Moved.md")
    home.save(FIRST, DAY_2).unlink()
    away.rename(path)
    assert home.save(SECOND, DAY_3) == path
    assert home.files() == [path]


def test_two_articles_with_one_title_get_two_files(home):
    first, second = home.save(FIRST), home.save(Draft(OTHER))
    assert second.name == "2026-12-24 SQLite enough 2.md"
    assert "Other text." in second.read_text() and "Other text." not in first.read_text()


def test_the_name_of_a_file_that_you_moved_can_go_to_another_article(home):
    path = home.save(FIRST)
    path.rename(home.vault / "Moved.md")
    assert home.save(Draft(OTHER)) == path
    other = path.read_bytes()
    assert home.save(SECOND, DAY_2) != path
    assert path.read_bytes() == other


def test_a_file_that_you_made_is_not_touched(home):
    home.reading.mkdir()
    mine = home.reading / "2026-12-24 SQLite enough.md"
    mine.write_bytes(MINE)
    assert home.save(FIRST).name == "2026-12-24 SQLite enough 2.md"
    assert mine.read_bytes() == MINE


def test_the_file_mode_is_normal_and_stays(home):
    old_mask = os.umask(0o022)
    try:
        path = home.save(FIRST)
        assert path.stat().st_mode & 0o777 == 0o644
        path.chmod(0o600)
        home.save(SECOND)
        assert path.stat().st_mode & 0o777 == 0o600
    finally:
        os.umask(old_mask)


def test_an_edit_during_a_save_stays(home, monkeypatch):
    path = home.save(FIRST)
    fsync, edits = os.fsync, []

    def edit_once(descriptor: int) -> None:
        fsync(descriptor)
        # The first call is for `saves.jsonl`. The second is for the new file, right before the rename.
        if len(edits) < 2:
            edits.append(edit(path))

    monkeypatch.setattr(os, "fsync", edit_once)
    home.save(SECOND, DAY_2)
    assert path.read_bytes().startswith(edits[-1])
    assert "Try a copy." in path.read_text() and home.files() == [path]


def test_many_saves_at_once_make_one_file(home):
    threads = [threading.Thread(target=home.save, args=(FIRST,)) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [path.name for path in home.files()] == ["2026-12-24 SQLite enough.md"]


def test_does_not_make_the_vault(home):
    home.vault.rmdir()
    with pytest.raises(ConfigError, match="No vault folder"):
        home.save(FIRST)
    assert not home.vault.exists()


def test_does_not_follow_a_link_out_of_the_vault(home, tmp_path):
    (tmp_path / "other").mkdir()
    home.reading.symlink_to(tmp_path / "other")
    with pytest.raises(ConfigError, match="inside the vault"):
        home.save(FIRST)
    assert list((tmp_path / "other").iterdir()) == []


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Why SQLite is enough", "Why SQLite is enough"),
        ('a/b\\c: "d" [e] #f ^g | h?', "a b c d e f g h"),
        ("...hidden", "hidden"),
        ("???", "a.example"),
        ("x" * 300, "x" * 120),
        ("日" * 100, "日" * 63),
    ],
)
def test_file_names(title, name):
    assert file_name(DAY_1, title, "https://a.example/enough") == f"2026-12-24 {name}"


KILLED = 9
WRITING_CODE = {writer.__file__, files.__file__}


def killed_at(step: int, action: Callable[[], object]) -> bool:
    """Runs `action` in a new process, which dies before line number `step`. False if `action` came to its end."""
    pid = os.fork()
    if pid == 0:
        lines = count(1)

        def trace(frame: FrameType, event: str, _: object) -> TraceFunction | None:
            if frame.f_code.co_filename not in WRITING_CODE:
                return None
            if event == "line" and next(lines) == step:
                os._exit(KILLED)
            return trace

        exit_code = 1
        try:
            sys.settrace(trace)
            action()
            exit_code = 0
        finally:
            os._exit(exit_code)
    exit_code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    assert exit_code in (0, KILLED)
    return exit_code == KILLED


def before_new(home: Home) -> None:
    pass


def before_rewrite(home: Home) -> None:
    home.save(FIRST)


def before_section(home: Home) -> None:
    edit(home.save(FIRST))


@pytest.fixture(params=[before_new, before_rewrite, before_section])
def crashes(request, tmp_path):
    """Gives the vault after a crash at each step of a save of SECOND, and the file as it was before the save."""

    def each():
        for step in count(1):
            home = Home(tmp_path / str(step))
            request.param(home)
            before = b"".join(path.read_bytes() for path in home.files())
            if not killed_at(step, lambda home=home: home.save(SECOND, DAY_2)):
                assert step > 50, "the trace did not see the save"
                return
            yield home, before

    finished = Home(tmp_path / "finished")
    request.param(finished)
    finished.save(SECOND, DAY_2)
    return each, finished.files()[0].read_bytes()


def test_a_save_after_a_crash_gives_the_same_file(crashes):
    each, expected = crashes
    for home, before in each():
        at_crash = [path.read_bytes() for path in home.files() if path.suffix == ".md"]
        assert at_crash in ([before], [expected]) or not (at_crash or before)
        home.save(SECOND, DAY_2)
        assert [path.read_bytes() for path in home.files()] == [expected]


def test_a_note_that_you_write_after_a_crash_is_saved(crashes):
    each, _ = crashes
    for home, before in each():
        home.save(replace(SECOND, note="Written after the crash."), DAY_3)
        [path] = home.files()
        text = path.read_text()
        assert "Written after the crash." in text and "Try a copy." in text and TEXT.split()[-1] in text
        assert not before.endswith(MINE) or path.read_bytes().startswith(before)


def test_an_edit_after_a_crash_stays(crashes):
    each, _ = crashes
    for home, _ in each():
        notes = [path for path in home.files() if path.suffix == ".md" and path.stat().st_size]
        edited = edit(notes[0]) if notes else b""
        home.save(replace(SECOND, note="Written after the crash."), DAY_3)
        [path] = home.files()
        assert path.read_bytes().startswith(edited)
        text = path.read_text()
        assert "Written after the crash." in text and "Try a copy." in text and "Steal this." in text


def test_text_that_you_type_in_the_empty_file_after_a_crash_stays(tmp_path):
    for step in count(1):
        home = Home(tmp_path / str(step))
        if not killed_at(step, lambda home=home: home.save(FIRST)):
            raise AssertionError("no crash left an empty file")
        if [path.stat().st_size for path in home.files()] == [0]:
            break
    [mine] = home.files()
    mine.write_bytes(MINE)
    saved = home.save(FIRST)
    assert mine.read_bytes() == MINE
    assert "Steal this." in saved.read_text() and len(home.files()) == 2
