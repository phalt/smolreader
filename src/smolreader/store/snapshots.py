"""One JSON file for each site, so that two refreshes never write one file."""

import fcntl
import json
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from smolreader.model import Sighting, UrlKey
from smolreader.store.files import write_atomic


@dataclass(frozen=True)
class Snapshot:
    """What we know about one site. `url` and `limit` are the settings of the last request.

    `live` is in its feed now, in its order. `gone` was in its feed before.
    `error` is why the last refresh failed. `wait_until` is when the site lets us ask again.
    """

    url: str | None = None
    limit: int | None = None
    live: tuple[Sighting, ...] = ()
    gone: tuple[Sighting, ...] = ()
    etag: str | None = None
    last_modified: str | None = None
    checked_at: datetime | None = None
    wait_until: datetime | None = None
    error: str | None = None


class SnapshotStore:
    def __init__(self, data_dir: Path) -> None:
        self.folder = data_dir / "sites"

    @contextmanager
    def lock(self, site_id: str) -> Generator[None]:
        """Waits while another smolreader refreshes the site, so that the older reply cannot replace the newer one."""
        self.folder.mkdir(parents=True, exist_ok=True)
        with (self.folder / f"{site_id}.lock").open("w") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield

    def read(self, site_id: str) -> Snapshot:
        """An empty snapshot when the file is missing or broken: the next refresh writes it again."""
        try:
            return _from_json(json.loads((self.folder / f"{site_id}.json").read_bytes()))
        except OSError, ValueError, KeyError, TypeError:
            return Snapshot()

    def write(self, site_id: str, snapshot: Snapshot) -> None:
        data = json.dumps(asdict(snapshot), ensure_ascii=False, default=datetime.isoformat)
        write_atomic(self.folder / f"{site_id}.json", data.encode())


def _from_json(data: dict[str, Any]) -> Snapshot:
    return Snapshot(
        url=data["url"],
        limit=data["limit"],
        live=tuple(map(_sighting, data["live"])),
        gone=tuple(map(_sighting, data["gone"])),
        etag=data["etag"],
        last_modified=data["last_modified"],
        checked_at=_time(data["checked_at"]),
        wait_until=_time(data["wait_until"]),
        error=data["error"],
    )


def _sighting(data: dict[str, Any]) -> Sighting:
    data["key"] = UrlKey(data["key"])
    data["posted_at"] = datetime.fromisoformat(data["posted_at"])
    data["first_seen"] = datetime.fromisoformat(data["first_seen"])
    return Sighting(**data)


def _time(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)
