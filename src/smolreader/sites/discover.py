"""Finds the feeds that a page names."""

from html.parser import HTMLParser

from smolreader.fetch import Page
from smolreader.sites.feed import web_url
from smolreader.urls import UrlKey, url_key

MAX_FEEDS = 10
_TYPES = {"application/rss+xml", "application/atom+xml", "application/rdf+xml"}


def feed_links(page: Page) -> tuple[str, ...]:
    """In the order of the page. A site puts its main feed first."""
    names = _Names()
    names.feed(page.body.decode("utf-8", errors="replace"))
    base = web_url(names.base, page.url) or page.url
    found: dict[UrlKey, str] = {}
    for link in names.links:
        if url := web_url(link, base):
            found.setdefault(url_key(url), url)
    return tuple(found.values())[:MAX_FEEDS]


class _Names(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str | None] = []
        self.base: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "base":
            self.base = self.base or values.get("href")
        elif tag == "link" and "alternate" in (values.get("rel") or "").lower().split():
            if (values.get("type") or "").partition(";")[0].strip().lower() in _TYPES:
                self.links.append(values.get("href"))
