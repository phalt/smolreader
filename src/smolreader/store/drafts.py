"""An article that you opened, with your highlights and notes. The vault gets it only when you save."""

import hashlib
import json
import os
import re
from collections.abc import Callable, Collection, Sequence
from contextlib import suppress
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from smolreader.model import Article, Assist, Highlight, UrlKey
from smolreader.store.files import left_from, write_atomic

_FILES = {"article.json", "highlights.jsonl", "note.md", "assist.json"}
_ID = re.compile(r"[0-9a-f]{16}")


@dataclass(frozen=True)
class Link:
    """A discussion of the article, for example on Lobsters."""

    name: str
    url: str


@dataclass(frozen=True)
class Draft:
    """`note` is the general note. `addresses` are the keys that open this draft."""

    article: Article
    links: tuple[Link, ...] = ()
    highlights: tuple[Highlight, ...] = ()
    note: str = ""
    assist: Assist | None = None
    addresses: tuple[UrlKey, ...] = ()


def draft_id(key: UrlKey) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16]


class Drafts:
    def __init__(self, data_dir: Path) -> None:
        self._root = data_dir / "drafts"

    def load(self, key: UrlKey) -> Draft | None:
        return self._load(self._root / draft_id(key))

    def with_notes(self) -> list[Draft]:
        """The drafts that have a highlight or a note, the last one that you changed first."""
        changed: dict[Path, float] = {}
        for path in (*self._root.glob("*/highlights.jsonl"), *self._root.glob("*/note.md")):
            if (stat := path.stat()).st_size:
                changed[path.parent] = max(stat.st_mtime, changed.get(path.parent, 0))
        folders = sorted(changed, key=lambda folder: changed[folder], reverse=True)
        return [draft for folder in folders if (draft := self._load(folder))]

    def _load(self, folder: Path) -> Draft | None:
        """You can break a file when you edit it. A broken article is no draft, and the other files lose only the broken
        part.
        """
        stored = _read_json(folder / "article.json")
        try:
            links = tuple(Link(**link) for link in stored.pop("links"))
            addresses = tuple(stored.pop("addresses"))
            article = Article(**stored)
        except KeyError, TypeError:
            return None
        return Draft(
            article=article,
            links=links,
            highlights=tuple(filter(None, map(_highlight, _lines(folder / "highlights.jsonl")))),
            note=(_read(folder / "note.md") or b"").decode(errors="replace"),
            assist=_assist(_read_json(folder / "assist.json")),
            addresses=addresses,
        )

    def save_article(self, article: Article, links: Sequence[Link], addresses: Sequence[UrlKey]) -> None:
        """The links are in the draft, because the story can leave the list before you save it again."""
        stored = asdict(article) | {"links": [asdict(link) for link in links], "addresses": list(addresses)}
        self._write(article.key, "article.json", json.dumps(stored, ensure_ascii=False, indent=2))

    def save_highlights(self, key: UrlKey, highlights: Sequence[Highlight]) -> None:
        """A line that you broke when you edited the file stays in it, because it can have a note."""
        path = self._root / draft_id(key) / "highlights.jsonl"
        lines = [json.dumps(asdict(highlight), ensure_ascii=False) for highlight in highlights]
        lines += [line for line in _lines(path) if _highlight(line) is None]
        self._write(key, path.name, "".join(f"{line}\n" for line in lines))

    def save_note(self, key: UrlKey, note: str) -> None:
        self._write(key, "note.md", note)

    def save_assist(self, key: UrlKey, assist: Assist) -> None:
        self._write(key, "assist.json", json.dumps(asdict(assist), ensure_ascii=False, indent=2))

    def mark_opened(self, key: UrlKey, now: datetime) -> None:
        with suppress(OSError):  # You can still read it.
            os.utime(self._root / draft_id(key) / "article.json", (now.timestamp(), now.timestamp()))

    def remove_old(self, last: datetime, keep: Callable[[Draft], bool]) -> None:
        """Deletes each draft that you did not open or change after `last`, when nothing in it is yours. The article is
        the last file to go, so the next run can end what a crash stopped.
        """
        for folder in list(self._root.glob("*")):
            if not _ID.fullmatch(folder.name):
                continue
            files = {path.name: path for path in folder.iterdir()}
            if any(path.stat().st_mtime > last.timestamp() for path in files.values()) or _has_yours(folder, files):
                continue
            draft = self._load(folder)
            if draft is None and "article.json" in files:
                continue  # You broke it, and you can repair it.
            if draft and keep(draft):
                continue
            for name in sorted(files, key=lambda name: name == "article.json"):
                files[name].unlink()
            folder.rmdir()

    def _write(self, key: UrlKey, name: str, text: str) -> None:
        write_atomic(self._root / draft_id(key) / name, text.encode())


def _has_yours(folder: Path, names: Collection[str]) -> bool:
    """Also when the app cannot read it."""
    if any((left_from(name) or name) not in _FILES and name != ".DS_Store" for name in names):
        return True
    if _lines(folder / "highlights.jsonl") or _lines(folder / "note.md"):
        return True
    assist = _assist(_read_json(folder / "assist.json"))
    return bool(assist.summary.strip() or assist.tags) if assist else "assist.json" in names


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _read_json(path: Path) -> dict[str, Any]:
    """An empty dictionary when the file is missing or broken."""
    try:
        found = json.loads(_read(path) or b"{}")
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def _lines(path: Path) -> list[str]:
    return [line for line in (_read(path) or b"").decode(errors="replace").split("\n") if line.strip()]


def _highlight(line: str) -> Highlight | None:
    try:
        found = Highlight(**json.loads(line))
    except ValueError, TypeError:
        return None
    texts, numbers = (found.id, found.quote, found.note or ""), (found.block, found.start, found.end)
    if not all(isinstance(text, str) for text in texts) or not all(type(number) is int for number in numbers):
        return None
    return found if 0 <= found.start < found.end else None


def _assist(reply: dict[str, Any]) -> Assist | None:
    match reply:
        case {"summary": str(summary), "tags": [*tags], "model": str(model)} if all(isinstance(t, str) for t in tags):
            return Assist(summary, tuple(tags), model)
    return None
