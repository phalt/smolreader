"""What each save put in the vault, and what that says about the file that is there now.

Only `writer.py` adds to `saves.jsonl` (D16). It adds `save_started` before it changes the vault, and `saved` after.
"""

import fcntl
import hashlib
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Literal

from smolreader.model import UrlKey
from smolreader.store.drafts import Draft
from smolreader.store.files import append_json_line, read_json_lines


@dataclass(frozen=True)
class Contents:
    """What a file has besides the article. `highlights` has the inline note of each highlight ID."""

    note: str
    highlights: Mapping[str, str]
    summary: str = ""
    tags: tuple[str, ...] = ()

    @classmethod
    def of(cls, draft: Draft) -> Contents:
        highlights = {h.id: (h.note or "").strip() for h in draft.highlights}
        summary, tags = (draft.assist.summary.strip(), draft.assist.tags) if draft.assist else ("", ())
        return cls(draft.note.strip(), highlights, summary, tags)

    def new_in(self, later: Contents) -> Contents:
        """What is in `later` and not here, or changed. To Obsidian, `#SQLite` and `#sqlite` are one tag."""
        note = later.note if later.note != self.note else ""
        changed = {id: text for id, text in later.highlights.items() if self._is_new(id, text)}
        summary = later.summary if later.summary != self.summary else ""
        here = {tag.lower() for tag in self.tags}
        return Contents(note, changed, summary, tuple(tag for tag in later.tags if tag.lower() not in here))

    def plus(self, added: Contents) -> Contents:
        return Contents(
            note=added.note or self.note,
            highlights={**self.highlights, **added.highlights},
            summary=added.summary or self.summary,
            tags=tuple(dict.fromkeys((*self.tags, *added.tags))),
        )

    def _is_new(self, id: str, text: str) -> bool:
        return id not in self.highlights or bool(text and text != self.highlights[id])


@dataclass(frozen=True)
class SaveRecord:
    """`sha256` is of the whole file after the save. `saved` is the date in the file. `contents` is what the file has
    after the save. `section` is the text that a section save adds.
    """

    state: Literal["save_started", "saved"]
    key: UrlKey
    path: Path
    sha256: str
    saved: date
    how: Literal["whole", "section"]
    contents: Contents
    section: str = ""

    def finished(self) -> SaveRecord:
        return replace(self, state="saved")

    def landed_in(self, data: bytes) -> bool:
        return self.section.encode() in data if self.how == "section" else self.sha256 == sha256(data)


@dataclass(frozen=True)
class NoFile:
    """You did not save the article, or you moved or deleted the file."""


@dataclass(frozen=True)
class Claimed:
    """A crash left our empty file."""

    record: SaveRecord


@dataclass(frozen=True)
class Landed:
    """A crash came after the write, before `saved`."""

    record: SaveRecord


@dataclass(frozen=True)
class Unedited:
    """The file has the bytes that the last save wrote."""

    record: SaveRecord
    data: bytes


@dataclass(frozen=True)
class Edited:
    """You changed the file, or it has a section. smolreader only adds to the end of it."""

    record: SaveRecord
    data: bytes


FileState = NoFile | Claimed | Landed | Unedited | Edited


def file_state(records: Sequence[SaveRecord], key: UrlKey, url: str, read: Callable[[Path], bytes | None]) -> FileState:
    """`records` are the saves of all articles. `read` gives None when there is no file."""
    # You can move a file, and then another article can get its name.
    owners = {record.path: record.key for record in records}
    mine = [record for record in records if record.key == key and owners[record.path] == key]
    while mine:
        record = mine.pop()
        data = read(record.path)
        if data is None:
            continue
        if record.state == "saved":
            edited = record.how == "section" or not record.landed_in(data)
            return Edited(record, data) if edited else Unedited(record, data)
        if record.how == "whole" and not data:
            return Claimed(record)
        if record.landed_in(data):
            return Landed(record)
        first_save = not any(earlier.path == record.path and earlier.state == "saved" for earlier in mine)
        if record.how == "whole" and first_save and url.encode() in data:
            return Landed(record)  # You edited the file after the crash.
    return NoFile()


class Saves:
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "saves.jsonl"

    @contextmanager
    def lock(self) -> Generator[None]:
        """One save at a time, also from two processes. A crash releases the lock."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("ab") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield

    def add(self, record: SaveRecord) -> None:
        stored = asdict(record) | {"path": str(record.path), "saved": record.saved.isoformat()}
        append_json_line(self._path, stored)

    def records(self) -> list[SaveRecord]:
        """Skips each line that is not a record."""
        return [record for line in read_json_lines(self._path) if (record := _parse(line))]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse(line: dict[str, Any]) -> SaveRecord | None:
    try:
        line["path"] = Path(line["path"])
        line["saved"] = date.fromisoformat(line["saved"])
        contents = Contents(**line["contents"])
        line["contents"] = replace(contents, tags=tuple(contents.tags))
        return SaveRecord(**line)
    except KeyError, TypeError, ValueError:
        return None
