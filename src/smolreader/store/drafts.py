"""An article that you opened, with your highlights and notes. The vault gets it only when you save."""

import hashlib
import json
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from smolreader.model import Article, Assist, Highlight, UrlKey
from smolreader.store.files import read_json_lines, write_atomic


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
            highlights=tuple(_highlights(read_json_lines(folder / "highlights.jsonl"))),
            note=(_read(folder / "note.md") or b"").decode(errors="replace"),
            assist=_assist(_read_json(folder / "assist.json")),
            addresses=addresses,
        )

    def save_article(self, article: Article, links: Sequence[Link], addresses: Sequence[UrlKey]) -> None:
        """The links are in the draft, because the story can leave the list before you save it again."""
        stored = asdict(article) | {"links": [asdict(link) for link in links], "addresses": list(addresses)}
        self._write(article.key, "article.json", json.dumps(stored, ensure_ascii=False, indent=2))

    def save_highlights(self, key: UrlKey, highlights: Sequence[Highlight]) -> None:
        lines = [json.dumps(asdict(highlight), ensure_ascii=False) + "\n" for highlight in highlights]
        self._write(key, "highlights.jsonl", "".join(lines))

    def save_note(self, key: UrlKey, note: str) -> None:
        self._write(key, "note.md", note)

    def _write(self, key: UrlKey, name: str, text: str) -> None:
        write_atomic(self._root / draft_id(key) / name, text.encode())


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


def _highlights(lines: Iterable[dict[str, Any]]) -> Iterator[Highlight]:
    for line in lines:
        try:
            yield Highlight(**line)
        except TypeError:
            continue


def _assist(reply: dict[str, Any]) -> Assist | None:
    try:
        return Assist(reply["summary"], tuple(reply["tags"]), reply["model"])
    except KeyError, TypeError:
        return None
