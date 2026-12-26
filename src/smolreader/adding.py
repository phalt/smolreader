"""Finds the feed of a new site, and adds the site."""

import re
import unicodedata
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from smolreader.config.sites import DEFAULT_LIMIT, MAX_TAG, SitesError, append_site, load_sites, with_feed
from smolreader.fetch import Fetcher, FetchFailed, NotModified, Page
from smolreader.model import Site
from smolreader.sites.discover import feed_links
from smolreader.sites.feed import FeedError, feed_title, parse_feed
from smolreader.sites.refresh import is_same_request, updated
from smolreader.store.events import Marks
from smolreader.store.snapshots import Snapshot, SnapshotStore
from smolreader.text import clean_line
from smolreader.urls import web_address

TITLES = 5
MAX_ID = 40


@dataclass(frozen=True)
class Found:
    """A feed that you can add. `others` has the other feeds that the page names. Nobody asked for them yet."""

    site: Site
    titles: tuple[str, ...]
    page: Page
    fetched_at: datetime
    others: tuple[str, ...] = ()


@dataclass(frozen=True)
class NotFound:
    message: str


def discover(typed: str, sites: Sequence[Site], now: datetime) -> Found | NotFound:
    address = web_address(typed)
    if address is None:
        return NotFound("Not a web address")
    if same := with_feed(sites, address):
        return _already_added(same)
    with Fetcher() as fetcher:
        reply = _ask(fetcher, address, sites, now)
        if not isinstance(reply, Page):
            return reply
        first_failure = None
        links = feed_links(reply)
        for number, link in enumerate(links, start=1):
            if same := with_feed(sites, link):
                return _already_added(same)
            reply = _ask(fetcher, link, sites, now)
            if isinstance(reply, Found):
                return replace(reply, others=links[number:])
            if isinstance(reply, NotFound):
                first_failure = first_failure or reply
    return first_failure or NotFound("No feed found")


def write_site(found: Found, name: str, tag: str, sites: Sequence[Site], config_dir: Path) -> Site:
    """Raises SitesError, and then nothing changed. `sites` is what the app has. The file can have other sites, because
    you can edit it while the app runs.
    """
    name, tag = clean_line(name), clean_line(tag)
    if not name or not tag:
        raise SitesError("No tag" if name else "No name")
    if len(tag) > MAX_TAG:
        raise SitesError(f"The tag has more than {MAX_TAG} characters")
    ids = {site.id for site in (*sites, *load_sites(config_dir))}
    site = replace(found.site, id=_site_id(name, found.site.url, ids), name=name, tag=tag)
    append_site(config_dir, site)
    return site


def write_snapshot(found: Found, site: Site, snapshots: SnapshotStore, marks: Marks) -> None:
    """Stores the articles that we already have, so that the next refresh does not ask for the feed again."""
    with snapshots.lock(site.id):
        old = snapshots.read(site.id)
        if not is_same_request(old, site):
            old = Snapshot()  # You removed another site that had this ID.
        snapshots.write(site.id, updated(old, site, found.page, found.fetched_at, marks))


def _already_added(site: Site) -> NotFound:
    return NotFound(f"Already added: {site.name}")


def _ask(fetcher: Fetcher, address: str, sites: Sequence[Site], now: datetime) -> Found | NotFound | Page:
    match fetcher.get(address):
        case FetchFailed(detail=detail):
            return NotFound(clean_line(detail))
        case NotModified():
            return NotFound("HTTP 304")  # We did not ask that, so the site is wrong.
        case page:
            try:
                name = feed_title(page) or _host(address)
            except FeedError:
                return page
    site_id = _site_id(name, address, {site.id for site in sites})
    tags = {site.tag for site in sites}
    site = Site(site_id, name, _tag(name, tags) or _tag(_host(address), tags), address, DEFAULT_LIMIT)
    titles = tuple(sighting.title for sighting in parse_feed(page, site, now)[:TITLES])
    return Found(site, titles, page, now)


def _host(address: str) -> str:
    return (urlsplit(address).hostname or "").removeprefix("www.")


def _site_id(name: str, address: str, taken: Collection[str]) -> str:
    first = _slug(name) or _slug(_host(address)) or "site"
    number, site_id = 1, first
    while site_id in taken:
        number += 1
        site_id = f"{first}-{number}"
    return site_id


def _slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", errors="ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:MAX_ID].rstrip("-")


def _tag(name: str, taken: Collection[str]) -> str:
    words = ["".join(filter(str.isalnum, word)).upper() for word in name.split()]
    words = [word for word in words if word][:MAX_TAG] or [""]
    start = "".join(word[0] for word in words[:-1])
    tags = [start + words[-1][:size] for size in range(1, MAX_TAG + 1 - len(start))]
    return next((tag for tag in tags if tag not in taken), tags[0])
