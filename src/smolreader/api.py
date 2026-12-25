"""What the CLI and the TUI use. Nothing here prints."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from smolreader import paths, rank
from smolreader.config.sites import SitesError, load_sites, sites_path
from smolreader.fetch import Fetcher
from smolreader.model import Site, Story
from smolreader.sites.refresh import is_due, is_same_request, updated
from smolreader.store.events import EventLog
from smolreader.store.snapshots import SnapshotStore

__all__ = ["Reader", "SitesError"]

REFRESH_THREADS = 8


def _now() -> datetime:
    return datetime.now(UTC)


class Reader:
    """Raises SitesError when `sites.toml` has an error."""

    def __init__(
        self, config_dir: Path | None = None, data_dir: Path | None = None, now: Callable[[], datetime] = _now
    ) -> None:
        config_dir = config_dir or paths.config_dir()
        data_dir = data_dir or paths.data_dir()
        self.now = now
        self.sites_path = sites_path(config_dir)
        self.sites = load_sites(config_dir)
        self.events = EventLog(data_dir)
        self._snapshots = SnapshotStore(data_dir)

    def refresh(self) -> None:
        """Asks each site that is due. A bad site does not stop the others."""
        now = self.now()
        due = [site for site in self.sites if is_due(self._snapshots.read(site.id), site, now)]
        if not due:
            return

        def one(site: Site) -> None:
            with self._snapshots.lock(site.id):
                old = self._snapshots.read(site.id)
                if not is_due(old, site, now):
                    return
                if not is_same_request(old, site):
                    old = replace(old, etag=None, last_modified=None)
                fetched = fetcher.get(site.url, old.etag, old.last_modified)
                # Read after the reply, because you can put a story in Later while the site is slow.
                self._snapshots.write(site.id, updated(old, site, fetched, now, self.events.read()))

        with Fetcher() as fetcher, ThreadPoolExecutor(REFRESH_THREADS) as pool:
            for _ in pool.map(one, due):
                pass

    def errors(self) -> dict[str, str]:
        """Why the last refresh of a site failed, by site ID."""
        found = {site.id: self._snapshots.read(site.id).error for site in self.sites}
        return {site_id: error for site_id, error in found.items() if error}

    def all_stories(self) -> list[Story]:
        return rank.balanced(self._stories(), self.now())

    def site_stories(self, site_id: str) -> list[Story]:
        """The order of the site, then the stories of the last 14 days that left it, newest first."""
        snapshot, marks, now = self._snapshots.read(site_id), self.events.read(), self.now()
        recent = [sighting for sighting in snapshot.gone if now - sighting.posted_at <= rank.MAX_AGE]
        gone = sorted(recent, key=lambda sighting: sighting.posted_at, reverse=True)
        stories = {story.key: story for story in self._stories()}
        keys = dict.fromkeys(marks.main_key(sighting.key) for sighting in (*snapshot.live, *gone))
        return [stories[key] for key in keys if key in stories]

    def _stories(self) -> list[Story]:
        snapshots = [self._snapshots.read(site.id) for site in self.sites]
        return rank.merge((s for snapshot in snapshots for s in (*snapshot.live, *snapshot.gone)), self.events.read())
