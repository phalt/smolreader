"""The only module that writes in the vault. It never changes a file that you edited: it adds a section to the end.

`file_name` comes from smolscribe `writers/file.py` at 46ad055.
"""

import os
import re
import shutil
from dataclasses import replace
from datetime import date
from itertools import count
from pathlib import Path
from urllib.parse import urlsplit

from smolreader.config.file import ConfigError
from smolreader.model import UrlKey
from smolreader.render.render import render_note, render_section
from smolreader.store.drafts import Draft, draft_id
from smolreader.store.saves import (
    Claimed,
    Contents,
    Edited,
    Landed,
    NoFile,
    SaveRecord,
    Saves,
    Unedited,
    file_state,
    sha256,
)

MAX_TITLE_LENGTH = 120
MAX_NAME_BYTES = 200

# Obsidian does not allow these characters in a file name, because links use them.
_NOT_IN_NAMES = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f]')


class _FileChanged(Exception):
    """The file is not the one that the save looked at. Look again."""


class Writer:
    def __init__(self, saves: Saves, vault: Path, folder: str, template_dir: Path) -> None:
        self._saves = saves
        self._vault = vault
        self._folder = folder
        self._template_dir = template_dir

    def save(self, draft: Draft, today: date) -> Path:
        with self._saves.lock():
            self._remove_temporary_file(draft.article.key)
            while True:
                try:
                    if path := self._next_step(draft, today):
                        return path
                except _FileChanged:
                    continue

    def _next_step(self, draft: Draft, today: date) -> Path | None:
        """Gives the path when the vault has everything in the draft."""
        article = draft.article
        match file_state(self._saves.records(), article.key, article.url, _read):
            case Landed(record):
                self._saves.add(record.finished())
                return None
            case NoFile():
                path = self._free_path(file_name(today, article.title, article.url))
                return self._write_whole(draft, path, today, None)
            case Claimed(record):
                return self._write_whole(draft, record.path, record.saved, b"")
            case Unedited(record, data):
                return self._write_whole(draft, record.path, record.saved, data)
            case Edited(record, data):
                return self._add_section(draft, record, today, data)

    def _write_whole(self, draft: Draft, path: Path, saved: date, old: bytes | None) -> Path:
        """`old` is None when there is no file yet."""
        key = draft.article.key
        data = render_note(draft, saved, self._template_dir).encode()
        if data == old:
            return path
        started = SaveRecord("save_started", key, path, sha256(data), saved, "whole", Contents.of(draft))
        self._saves.add(started)
        if old is None:
            _claim(path)
        _replace(path, data, old or b"", _temporary_path(path, key))
        self._saves.add(started.finished())
        return path

    def _add_section(self, draft: Draft, last: SaveRecord, today: date, old: bytes) -> Path:
        added = last.contents.new_in(Contents.of(draft))
        if added == Contents("", {}):
            return last.path
        highlights = [h for h in draft.highlights if h.id in added.highlights]
        assist = replace(draft.assist, summary=added.summary, tags=added.tags) if draft.assist else None
        section = render_section(today, added.note, highlights, assist)
        data = (b"" if old.endswith(b"\n") else b"\n") + section.encode()
        contents = last.contents.plus(added)
        started = SaveRecord(
            "save_started", last.key, last.path, sha256(old + data), today, "section", contents, section
        )
        self._saves.add(started)
        _append(last.path, data)
        self._saves.add(started.finished())
        return last.path

    def _free_path(self, name: str) -> Path:
        if not self._vault.is_dir():
            raise ConfigError(f"No vault folder: {self._vault}")
        folder = self._vault / self._folder
        if not folder.resolve().is_relative_to(self._vault.resolve()):
            raise ConfigError(f"folder must be inside the vault: {self._folder}")
        folder.mkdir(parents=True, exist_ok=True)
        paths = (folder / (f"{name}.md" if copy == 1 else f"{name} {copy}.md") for copy in count(1))
        return next(path for path in paths if not os.path.lexists(path))

    def _remove_temporary_file(self, key: UrlKey) -> None:
        records = [record for record in self._saves.records() if record.key == key]
        if records and records[-1].state == "save_started":
            _temporary_path(records[-1].path, key).unlink(missing_ok=True)


def file_name(saved: date, title: str, url: str) -> str:
    """The name without `.md`."""
    name = f"{saved.isoformat()} {_safe(title) or _safe(urlsplit(url).hostname or '')}"
    return name.encode()[:MAX_NAME_BYTES].decode(errors="ignore").rstrip()


def _safe(text: str) -> str:
    """Removes leading dots too, because they hide a file."""
    name = " ".join(_NOT_IN_NAMES.sub(" ", text).split()).lstrip(".").strip()
    return name[:MAX_TITLE_LENGTH].rstrip()


def _temporary_path(path: Path, key: UrlKey) -> Path:
    """A fixed name, so the next save can remove the file that a crash left."""
    return path.with_name(f".smolreader-{draft_id(key)}.tmp")


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _claim(path: Path) -> None:
    try:
        path.open("xb").close()
    except FileExistsError:
        raise _FileChanged from None


def _replace(path: Path, data: bytes, old: bytes, temporary: Path) -> None:
    try:
        with temporary.open("wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        shutil.copymode(path, temporary)
        if _read(path) != old:
            raise _FileChanged
        os.replace(temporary, path)
    except FileNotFoundError:
        raise _FileChanged from None  # You moved or deleted the file.
    finally:
        temporary.unlink(missing_ok=True)


def _append(path: Path, data: bytes) -> None:
    """Mode "a" writes at the end, so an edit that Obsidian saves at this moment stays."""
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND)
    except FileNotFoundError:
        raise _FileChanged from None
    with open(descriptor, "ab", buffering=0) as file:
        while data:
            data = data[file.write(data) :]
        os.fsync(file.fileno())
