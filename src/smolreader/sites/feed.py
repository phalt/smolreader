"""Turns a feed into sightings. The only module that imports feedparser."""

import html
import io
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from smolreader.fetch import Page
from smolreader.model import Sighting, Site, UrlKey
from smolreader.text import clean_line, clean_text
from smolreader.urls import is_web_url, url_key

# These run on text from the network, so no pattern may read the same text twice.
_TAG = re.compile(r"<[^<>]+>")
_LINK = re.compile(r"<a\b[^<>]*>(?:(?!<a\b).)*?</a>", re.DOTALL | re.IGNORECASE)
_BUBBLES_LINK = re.compile(r'\s*<p><a href="([^"]+)">[^<]*Open on Bubbles</a></p>')


class FeedError(Exception):
    pass


def _parse(page: Page) -> Any:
    import feedparser

    headers = {"content-type": page.media_type + (f"; charset={page.charset}" if page.charset else "")}
    # A stream, because feedparser opens text that looks like an address or a file name.
    # `text.clean_*` makes the text safe for a terminal, so feedparser does not need to change the HTML.
    try:
        feed = feedparser.parse(io.BytesIO(page.body), response_headers=headers, sanitize_html=False)
    except Exception as error:  # feedparser raises many types for broken XML. One bad site must not stop the list.
        raise FeedError("broken feed") from error
    if not feed.get("version"):
        raise FeedError("not a feed")
    return feed


def parse_feed(page: Page, site: Site, now: datetime) -> tuple[Sighting, ...]:
    found: dict[UrlKey, Sighting] = {}
    for rank, entry in enumerate(_parse(page).entries[: site.limit], start=1):
        sighting = _sighting(entry, page.url, site.id, rank, now)
        if sighting is not None:
            found.setdefault(sighting.key, sighting)
    return tuple(found.values())


def feed_title(page: Page) -> str:
    """What the feed calls itself, or an empty text."""
    return _title(_parse(page).feed)


def _sighting(entry: Mapping[str, Any], base: str, site_id: str, rank: int, now: datetime) -> Sighting | None:
    url = web_url(entry.get("link"), base)
    if url is None:
        return None
    body = _body(entry)
    discussion = web_url(entry.get("comments"), base)
    if match := _BUBBLES_LINK.match(body):
        discussion = web_url(html.unescape(match[1]), base)
        body = body[match.end() :]
    return Sighting(
        site_id=site_id,
        key=url_key(url),
        url=url,
        title=_title(entry) or urlsplit(url).netloc + urlsplit(url).path,
        rank=rank,
        posted_at=_posted_at(entry, now),
        first_seen=now,
        discussion_url=discussion,
        feed_html=body if _has_words(body) else None,
    )


def web_url(link: object, base: str) -> str | None:
    """The full address of a link in a feed or a page. None when the app must not open it."""
    if not isinstance(link, str) or not link.strip():
        return None
    try:
        url = urljoin(base, clean_line(link))
    except ValueError:
        return None
    return url if is_web_url(url) else None


def _title(entry: Mapping[str, Any]) -> str:
    title = entry.get("title", "")
    if entry.get("title_detail", {}).get("type") != "text/plain":
        title = html.unescape(_TAG.sub("", title))
    return clean_line(title)


def _body(entry: Mapping[str, Any]) -> str:
    content = entry.get("content") or [{}]
    return clean_text(content[0].get("value") or entry.get("summary") or "")


def _has_words(body: str) -> bool:
    """False for a body that is only links, such as the "Comments" link of Hacker News."""
    return bool(clean_line(html.unescape(_TAG.sub(" ", _LINK.sub("", body)))))


def _posted_at(entry: Mapping[str, Any], now: datetime) -> datetime:
    """`now` when the feed gives no date. A date in the future would keep a story at the top."""
    # `keys`, because feedparser warns when `get` looks for an update date that the feed does not have.
    parsed = next(
        (entry[name] for name in ("published_parsed", "updated_parsed") if name in entry.keys() and entry[name]), None
    )
    if parsed is None:
        return now
    try:
        return min(datetime(*parsed[:6], tzinfo=UTC), now)
    except ValueError:
        return now
