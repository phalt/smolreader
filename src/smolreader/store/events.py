"""`events.jsonl` holds what you do in the list. The last event about a story wins."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

from smolreader.model import UrlKey
from smolreader.store.files import append_json_line, read_json_lines

Mark = Literal["opened", "hidden", "later"]


@dataclass(frozen=True)
class Marks:
    """`same_as` gives the key to use in place of another key."""

    opened: frozenset[UrlKey] = frozenset()
    hidden: frozenset[UrlKey] = frozenset()
    later: frozenset[UrlKey] = frozenset()
    same_as: dict[UrlKey, UrlKey] = field(default_factory=dict)

    def main_key(self, key: UrlKey) -> UrlKey:
        seen = set()
        while key in self.same_as and key not in seen:
            seen.add(key)
            key = self.same_as[key]
        return key


class EventLog:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "events.jsonl"

    def mark(self, mark: Mark, key: UrlKey, on: bool, now: datetime) -> None:
        append_json_line(self.path, {"type": mark, "key": key, "on": on, "at": now.isoformat()})

    def same_as(self, key: UrlKey, main: UrlKey, now: datetime) -> None:
        """Two addresses show one article. Skips a pair that is already one story, so no loop can start."""
        marks = self.read()
        key, main = marks.main_key(key), marks.main_key(main)
        if key != main:
            append_json_line(self.path, {"type": "same_as", "key": key, "main": main, "at": now.isoformat()})

    def read(self) -> Marks:
        marks: dict[object, dict[UrlKey, bool]] = {"opened": {}, "hidden": {}, "later": {}}
        same_as: dict[UrlKey, UrlKey] = {}
        for record in read_json_lines(self.path):
            match record:
                case {"type": "same_as", "key": str(key), "main": str(main)}:
                    same_as[UrlKey(key)] = UrlKey(main)
                case {"type": "opened" | "hidden" | "later" as mark, "key": str(key), "on": bool(on)}:
                    marks[mark].pop(UrlKey(key), None)  # The last event goes to the end.
                    marks[mark][UrlKey(key)] = on
        found = Marks(same_as=same_as)
        opened, hidden, later = (_marked(marks[mark], found) for mark in ("opened", "hidden", "later"))
        return Marks(opened, hidden, later, same_as)


def _marked(events: dict[UrlKey, bool], marks: Marks) -> frozenset[UrlKey]:
    """The last event wins, also when two addresses became one story after the first event."""
    last = {marks.main_key(key): on for key, on in events.items()}
    return frozenset(key for key, on in last.items() if on)
