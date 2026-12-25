"""What the CLI and the TUI use. Nothing here prints."""

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from smolreader import paths, rank
from smolreader.config.file import ConfigError, load
from smolreader.config.sites import SitesError, load_sites, sites_path
from smolreader.extract import Cancelled, extract, extract_feed, main_address
from smolreader.fetch import Fetcher, FetchFailed, Page
from smolreader.model import Article, Extraction, NoArticle, Site, Story, UrlKey
from smolreader.sites.refresh import is_due, is_same_request, updated
from smolreader.store.drafts import Drafts, Link
from smolreader.store.events import EventLog
from smolreader.store.saves import Saves
from smolreader.store.snapshots import SnapshotStore
from smolreader.urls import url_key
from smolreader.writer import Writer

__all__ = ["Cancelled", "ConfigError", "Reader", "SitesError"]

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
        self.drafts = Drafts(data_dir)
        self._snapshots = SnapshotStore(data_dir)
        self._saves = Saves(data_dir)
        self._config_dir = config_dir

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

    def read(self, url: str, cancel: threading.Event | None = None) -> Extraction:
        """Gets the page only when there is no draft. `url` must pass `is_web_url`. Raises Cancelled when you set
        `cancel`. The key of the article is the key of its draft. Give it to `save`.
        """
        key = url_key(url)
        marks = self.events.read()
        main = marks.main_key(key)
        story = next((story for story in self._stories() if story.key == main), None)
        links = self._discussions(story)
        same = [other for other in {*marks.same_as, *marks.same_as.values()} if marks.main_key(other) == main]
        for draft in filter(None, map(self.drafts.load, [key, *sorted(same)])):
            # The story can be on more sites than when you first opened it.
            all_links = list(dict.fromkeys([*draft.links, *links]))
            if all_links != list(draft.links):
                self.drafts.save_article(draft.article, all_links)
            return draft.article

        cancel = cancel or threading.Event()
        title = story.sightings[0].title if story else ""
        found = self._read_page(url, key, title, cancel)
        feed_html = next((s.feed_html for s in story.sightings if s.feed_html), None) if story else None
        if isinstance(found, NoArticle) and feed_html:
            from_feed = extract_feed(feed_html, key, url, title, cancel)
            found = from_feed if isinstance(from_feed, Article) else found
        if isinstance(found, Article):
            self.drafts.save_article(found, links)
        return found

    def save(self, key: UrlKey) -> Path:
        """Puts the draft in the vault. Raises ConfigError when you must change a file or a folder."""
        draft = self.drafts.load(key)
        if draft is None:
            raise LookupError(f"no draft for {key}")
        writer = Writer(self._saves, load(self._config_dir), self._config_dir / "templates")
        return writer.save(draft, self.now().astimezone().date())

    def _read_page(self, url: str, key: UrlKey, title: str, cancel: threading.Event) -> Extraction:
        with Fetcher() as fetcher:
            fetched = fetcher.get(url)
        match fetched:
            case Page() as page:
                found = extract(page, key, cancel, title=title)
                if isinstance(found, Article) and (address := main_address(page, url)):
                    self.events.same_as(key, url_key(address), self.now())
                return found
            case FetchFailed(reason):
                return NoArticle(reason)
            case _:
                return NoArticle("unreachable")  # "Not modified", but we did not ask that.

    def _discussions(self, story: Story | None) -> list[Link]:
        names = {site.id: site.name for site in self.sites}
        sightings = story.sightings if story else ()
        return [Link(names[s.site_id], s.discussion_url) for s in sightings if s.discussion_url]

    def _stories(self) -> list[Story]:
        snapshots = [self._snapshots.read(site.id) for site in self.sites]
        return rank.merge((s for snapshot in snapshots for s in (*snapshot.live, *snapshot.gone)), self.events.read())
