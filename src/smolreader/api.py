"""What the CLI and the TUI use. Nothing here prints."""

import threading
from collections import Counter
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from smolreader import adding, lists, pages, paths, rank
from smolreader.adding import Found, NotFound
from smolreader.assist import AssistCall, Ollama
from smolreader.config import THEMES, FormatError, MascotConfig, Palette, load_themes
from smolreader.config.file import Config, ConfigError, config_path, load
from smolreader.config.sites import SitesError, load_sites, sites_path
from smolreader.extract import Cancelled, extract_feed
from smolreader.fetch import Fetcher
from smolreader.highlights import placed
from smolreader.lists import Entry, Listing, Place
from smolreader.model import Article, Extraction, Site, Step, Story, UrlKey
from smolreader.prose import to_prose
from smolreader.sites.refresh import is_due, is_same_request, updated
from smolreader.store.drafts import Draft, Drafts, Link
from smolreader.store.events import EventLog, Marks
from smolreader.store.saves import Saves
from smolreader.store.snapshots import Snapshot, SnapshotStore
from smolreader.urls import url_key
from smolreader.writer import Writer

__all__ = ["Appearance", "Cancelled", "ConfigError", "Reader", "SitesError"]

REFRESH_THREADS = 8
SAME_START = 300
"""Two texts of one article have this many characters in common at the start."""

UNUSED_DRAFT_AGE = timedelta(days=30)


@dataclass(frozen=True)
class Appearance:
    """`error` is why a part of it is the default and not what you asked for."""

    theme: str
    themes: Mapping[str, Palette]
    mascot: MascotConfig
    error: str | None = None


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

    def config(self) -> Config:
        """Raises ConfigError."""
        return load(self._config_dir)

    def write_config(self, before: Config, after: Config) -> None:
        """Raises ConfigError, and then nothing changed."""
        from smolreader.config.edit import write_config

        write_config(self._config_dir, before, after)

    def themes(self) -> tuple[dict[str, Palette], dict[str, FormatError]]:
        return load_themes(self._config_dir / "themes")

    def appearance(self) -> Appearance:
        try:
            config, error = self.config(), None
        except ConfigError as found:
            config, error = Config(), str(found)
        themes, errors = self.themes()
        if config.theme not in themes:
            error = str(errors.get(config.theme, f"No theme {config.theme}"))
            return Appearance(Config().theme, THEMES, config.mascot, error)
        return Appearance(config.theme, themes, config.mascot, error)

    def refresh(self, done: Callable[[Site], None] = lambda site: None) -> int:
        """Asks each site that is due, and gives their number. A bad site does not stop the others. Calls `done` after
        each site, in another thread.
        """
        now = self.now()
        due = [site for site in self.sites if is_due(self._snapshots.read(site.id), site, now)]
        if not due:
            return 0

        def ask(site: Site) -> None:
            with self._snapshots.lock(site.id):
                old = self._snapshots.read(site.id)
                if not is_due(old, site, now):
                    return
                if not is_same_request(old, site):
                    old = replace(old, etag=None, last_modified=None)
                fetched = fetcher.get(site.url, old.etag, old.last_modified)
                # Read after the reply, because you can put a story in Later while the site is slow.
                self._snapshots.write(site.id, updated(old, site, fetched, now, self.events.read()))

        def one(site: Site) -> None:
            ask(site)
            done(site)

        with Fetcher() as fetcher, ThreadPoolExecutor(REFRESH_THREADS) as pool:
            for _ in pool.map(one, due):
                pass
        return len(due)

    def discover(self, address: str) -> Found | NotFound:
        """Finds the feed of a site. `address` is what a person typed."""
        return adding.discover(address, self.sites, self.now())

    def add(self, found: Found, name: str, tag: str) -> Site:
        """Raises SitesError, and then nothing changed."""
        site = adding.write_site(found, name, tag, self.sites, self._config_dir)
        adding.write_snapshot(found, site, self._snapshots, self.events.read())
        self.sites = (*self.sites, site)  # Other threads look up a list by the IDs that are here, so only add to it.
        return site

    def places(self) -> list[Place]:
        """The rows of the sidebar."""
        sites = [Place("site", site.name, site.id) for site in self.sites]
        return [lists.ALL, lists.LATER, lists.NOTES, lists.SAVED, *sites]

    def listing(self, place: Place) -> Listing:
        marks, snapshots = self.events.read(), self._read_snapshots()
        stories = _merged(snapshots, marks)
        by_key = {story.key: story for story in stories}
        checked = [snapshot.checked_at for snapshot in snapshots.values() if snapshot.checked_at]
        updated = max(checked, default=None)
        match place.kind:
            case "all":
                entries = [lists.from_story(s, marks, self.sites) for s in rank.balanced(stories, self.now())]
            case "later":
                later = sorted((s for s in stories if s.key in marks.later), key=rank.posted_at, reverse=True)
                entries = [lists.from_story(story, marks, self.sites) for story in later]
            case "site":
                snapshot = snapshots[place.site_id]
                updated = snapshot.checked_at
                found = lists.of_site(snapshot, by_key, marks, self.now())
                entries = [lists.from_story(story, marks, self.sites, place.site_id) for story in found]
            case "notes":
                updated = None
                last = {record.key: record for record in lists.last_saves(self._saves.records())}
                drafts = [d for d in self.drafts.with_notes() if lists.has_unsaved_notes(d, last.get(d.article.key))]
                entries = [lists.from_draft(draft, by_key, marks, self.sites) for draft in drafts]
            case "saved":
                updated = None
                saves = [(self.drafts.load(r.key), r.saved) for r in lists.last_saves(self._saves.records())]
                entries = [lists.from_draft(d, by_key, marks, self.sites, day) for d, day in saves if d]
        return Listing(tuple(entries), updated, _errors(snapshots))

    def saved_path(self, entry: Entry) -> Path | None:
        """Where the last save put the article. None when another article has that name now."""
        records = self._saves.records()
        owners = {record.path: record.key for record in records}
        keys = {entry.draft} if entry.draft else {draft.article.key for draft in self._drafts_of(url_key(entry.url))}
        last = next((record for record in lists.last_saves(records) if record.key in keys), None)
        return last.path if last and owners[last.path] == last.key else None

    def errors(self) -> dict[str, str]:
        """Why the last refresh of a site failed, by site ID."""
        return _errors(self._read_snapshots())

    def all_stories(self) -> list[Story]:
        return rank.balanced(self._stories(), self.now())

    def site_stories(self, site_id: str) -> list[Story]:
        marks, snapshots = self.events.read(), self._read_snapshots()
        stories = {story.key: story for story in _merged(snapshots, marks)}
        return lists.of_site(snapshots[site_id], stories, marks, self.now())

    def open(
        self, entry: Entry, cancel: threading.Event | None = None, step: Callable[[Step], None] = lambda step: None
    ) -> Extraction:
        """The draft of the row, or else what `read` gives. The address of a draft can be one that opens no draft,
        because a page can redirect to an address that it shares with other pages.
        """
        if entry.draft and (draft := self.drafts.load(entry.draft)):
            self.drafts.mark_opened(entry.draft, self.now())
            return draft.article
        return self.read(entry.url, cancel, step)

    def read(
        self, url: str, cancel: threading.Event | None = None, step: Callable[[Step], None] = lambda step: None
    ) -> Extraction:
        """Gets the page only when there is no draft. `url` must pass `is_web_url`. Raises Cancelled when you set
        `cancel`. The key of the article is the key of its draft. Give it to `save`. Calls `step`
        when each step starts, but not when there is a draft.
        """
        key = url_key(url)
        main = self.events.read().main_key(key)
        story = next((story for story in self._stories() if story.key == main), None)
        links = self._discussions(story)
        for draft in self._drafts_of(key):
            if key in draft.addresses:
                return self._opened_again(draft, key, links)

        cancel = cancel or threading.Event()
        title = story.sightings[0].title if story else ""
        found, address = pages.get(url, key, title, cancel, step)
        if isinstance(found, Article):
            return self._opened(found, address, links)
        if feeds := [s.feed_html for s in story.sightings if s.feed_html] if story else []:
            step("reading")
            from_feed = extract_feed(max(feeds, key=len), key, url, title, cancel)
            if isinstance(from_feed, Article):
                self.drafts.save_article(from_feed, links, [key])
                return from_feed
        return found

    def get_again(self, article: Article, cancel: threading.Event) -> Extraction:
        """The article from its page as it is now. Stores nothing. It never gives the feed text, because that is often
        only a part of the article. Raises Cancelled when you set `cancel`.
        """
        return pages.get(article.url, article.key, article.title, cancel)[0]

    def _opened(self, article: Article, address: str | None, links: list[Link]) -> Article:
        """`address` is what the page calls itself. Sites get this wrong, so two drafts are one article only when they
        also start with the same text.
        """
        if address:
            main = url_key(address)
            drafts = self._drafts_of(main)
            same = next((draft for draft in drafts if _starts_the_same(draft.article, article)), None)
            if same or not drafts:
                self.events.same_as(article.key, main, self.now())
            if same:
                return self._opened_again(same, article.key, links)
        self.drafts.save_article(article, links, list(dict.fromkeys([article.key, url_key(article.url)])))
        return article

    def _opened_again(self, draft: Draft, key: UrlKey, links: list[Link]) -> Article:
        """The story can be on more sites than when you first opened it."""
        all_links = list(dict.fromkeys([*draft.links, *links]))
        addresses = list(dict.fromkeys([*draft.addresses, key]))
        if (all_links, addresses) != (list(draft.links), list(draft.addresses)):
            self.drafts.save_article(draft.article, all_links, addresses)
        self.drafts.mark_opened(draft.article.key, self.now())
        return draft.article

    def _drafts_of(self, key: UrlKey) -> list[Draft]:
        """The drafts of every address that `same_as` joins to `key`."""
        marks = self.events.read()
        main = marks.main_key(key)
        joined = sorted(k for k in {*marks.same_as, *marks.same_as.values()} if marks.main_key(k) == main)
        return [draft for k in dict.fromkeys([key, *joined]) if (draft := self.drafts.load(k))]

    def remove_old_drafts(self) -> None:
        """Keeps each one that has something of yours, that you saved or that is in Later."""
        marks, saved = self.events.read(), {record.key for record in self._saves.records()}

        def keep(draft: Draft) -> bool:
            keys = {marks.main_key(key) for key in (draft.article.key, *draft.addresses)}
            return draft.article.key in saved or not keys.isdisjoint(marks.later)

        self.drafts.remove_old(self.now() - UNUSED_DRAFT_AGE, keep)

    def save(self, key: UrlKey) -> Path:
        """Puts the draft in the vault. Raises ConfigError when you must change a file or a folder."""
        draft = self.drafts.load(key)
        if draft is None:
            raise LookupError(f"no draft for {key}")
        config = self.config()
        if config.vault is None:
            raise ConfigError(f"No vault in {config_path(self._config_dir)}")
        writer = Writer(self._saves, config.vault, config.folder, self._config_dir / "templates")
        texts = {prose.number: prose.text for prose in to_prose(draft.article.markdown, draft.article.url)}
        draft = replace(draft, highlights=placed(draft.highlights, texts))
        return writer.save(draft, self.now().astimezone().date())

    def ollama(self) -> Ollama:
        """Raises ConfigError when there is no model."""
        ollama = self.config().ollama
        if ollama is None:
            raise ConfigError(f"No model in {config_path(self._config_dir)}")
        return ollama

    def assist_call(self, article: Article) -> AssistCall:
        """The request for a summary and tags. It does not start. Raises ConfigError when there is no model."""
        return AssistCall(self.ollama(), article, self.known_tags())

    def known_tags(self) -> tuple[str, ...]:
        """The tags in your saved articles, the most used first. Of two that are used as often, the newest is first."""
        saves = lists.last_saves(self._saves.records())
        return tuple(tag for tag, _ in Counter(tag for save in saves for tag in save.contents.tags).most_common())

    def _discussions(self, story: Story | None) -> list[Link]:
        names = {site.id: site.name for site in self.sites}
        sightings = story.sightings if story else ()
        return [Link(names[s.site_id], s.discussion_url) for s in sightings if s.discussion_url]

    def _read_snapshots(self) -> dict[str, Snapshot]:
        return {site.id: self._snapshots.read(site.id) for site in self.sites}

    def _stories(self) -> list[Story]:
        return _merged(self._read_snapshots(), self.events.read())


def _merged(snapshots: Mapping[str, Snapshot], marks: Marks) -> list[Story]:
    return rank.merge((s for snapshot in snapshots.values() for s in (*snapshot.live, *snapshot.gone)), marks)


def _errors(snapshots: Mapping[str, Snapshot]) -> dict[str, str]:
    return {site_id: snapshot.error for site_id, snapshot in snapshots.items() if snapshot.error}


def _starts_the_same(first: Article, second: Article) -> bool:
    return (first.title, first.markdown[:SAME_START]) == (second.title, second.markdown[:SAME_START])
