"""The types that every part shares. Parsers build them where data enters the app. Code inside the app trusts them."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, NewType

UrlKey = NewType("UrlKey", str)
"""Compares links. Only `urls.url_key` makes one. Never open it: open the original URL."""


@dataclass(frozen=True)
class Site:
    """`tag` has at most 3 characters. The list shows it. `url` is the address of the feed."""

    id: str
    name: str
    tag: str
    url: str
    limit: int


@dataclass(frozen=True)
class Sighting:
    """One site shows one link. `rank` is the position on the site, from 1."""

    site_id: str
    key: UrlKey
    url: str
    title: str
    rank: int
    posted_at: datetime
    first_seen: datetime
    discussion_url: str | None = None
    feed_html: str | None = None


@dataclass(frozen=True)
class Story:
    """One row in the list. `sightings` is never empty."""

    key: UrlKey
    sightings: tuple[Sighting, ...]


@dataclass(frozen=True)
class Article:
    """`url` is the address after redirects."""

    key: UrlKey
    url: str
    title: str
    author: str | None
    published: str | None
    markdown: str
    words: int


@dataclass(frozen=True)
class NoArticle:
    reason: Literal["unreachable", "blocked", "too_big", "not_html", "unreadable", "too_little_text"]


Extraction = Article | NoArticle

Step = Literal["getting", "reading"]


@dataclass(frozen=True)
class Highlight:
    """`block` is the paragraph number. `start` and `end` are positions in the plain text of the paragraph."""

    id: str
    block: int
    start: int
    end: int
    quote: str
    note: str | None = None


@dataclass(frozen=True)
class Assist:
    """What the model wrote about an article."""

    summary: str
    tags: tuple[str, ...]
    model: str
