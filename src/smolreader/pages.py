"""Gets an article from its page. Stores nothing."""

import threading
from collections.abc import Callable

from smolreader.extract import extract, main_address
from smolreader.fetch import Fetcher, FetchFailed, NotModified, Page
from smolreader.model import Article, Extraction, NoArticle, Step, UrlKey


def get(
    url: str, key: UrlKey, title: str, cancel: threading.Event, step: Callable[[Step], None] = lambda step: None
) -> tuple[Extraction, str | None]:
    """The article, and the address that its page gives for itself. `title` is for a page that does not name itself.
    Raises Cancelled when you set `cancel`.
    """
    step("getting")
    with Fetcher() as fetcher:
        fetched = fetcher.get(url)
    match fetched:
        case Page() as page:
            step("reading")
            found = extract(page, key, cancel, title=title)
            return found, main_address(page, url) if isinstance(found, Article) else None
        case FetchFailed(reason):
            return NoArticle(reason), None
        case NotModified():
            return NoArticle("unreachable"), None  # We did not ask that, so the site is wrong.


def doubt(old: Article, new: Article) -> str | None:
    """Why the new text can be another page. Some sites answer with a bot check, a paywall or their home page, and with
    HTTP 200.
    """
    if new.words * 2 < old.words:
        return f"{new.words} words, was {old.words}"
    return new.title if new.title != old.title else None
