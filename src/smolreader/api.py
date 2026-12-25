"""What the CLI and the TUI can do."""

import threading
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from smolreader.config.file import Config
from smolreader.extract import extract, extract_feed
from smolreader.fetch import Fetcher, FetchFailed, Page
from smolreader.model import Article, Extraction, NoArticle, UrlKey
from smolreader.store.drafts import Drafts, Link
from smolreader.store.saves import Saves
from smolreader.urls import url_key
from smolreader.writer import Writer


def read_article(
    url: str,
    *,
    fetcher: Fetcher,
    data_dir: Path,
    title: str = "",
    feed_html: str | None = None,
    links: Sequence[Link] = (),
    cancel: threading.Event | None = None,
) -> Extraction:
    """Gets the page only when there is no draft. `url` must pass `is_web_url`. `title`, `feed_html` and `links` come
    from the list. Raises `extract.Cancelled` when you set `cancel`.
    """
    key = url_key(url)
    cancel = cancel or threading.Event()
    drafts = Drafts(data_dir)
    if draft := drafts.load(key):
        # The story can be on more sites than when you first opened it.
        all_links = tuple(dict.fromkeys([*draft.links, *links]))
        if all_links != draft.links:
            drafts.save_article(draft.article, all_links)
        return draft.article
    found = _from_page(url, key, title, fetcher, cancel)
    if isinstance(found, NoArticle) and feed_html:
        from_feed = extract_feed(feed_html, key, url, title, cancel)
        found = from_feed if isinstance(from_feed, Article) else found
    if isinstance(found, Article):
        drafts.save_article(found, links)
    return found


def _from_page(url: str, key: UrlKey, title: str, fetcher: Fetcher, cancel: threading.Event) -> Extraction:
    match fetcher.get(url):
        case Page() as page:
            return extract(page, key, cancel, title=title)
        case FetchFailed(reason):
            return NoArticle(reason)
        case _:
            return NoArticle("unreachable")  # "Not modified", but we did not ask that.


def save_article(key: UrlKey, *, data_dir: Path, config: Config, template_dir: Path, today: date) -> Path:
    """Puts the draft in the vault. Call `read_article` first."""
    draft = Drafts(data_dir).load(key)
    if draft is None:
        raise LookupError(f"no draft for {key}")
    return Writer(Saves(data_dir), config, template_dir).save(draft, today)
