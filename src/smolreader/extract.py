"""Turns a web page into an article. The only module that imports pydefuddle.

pydefuddle runs in a child process, because a cancel can stop a process but not a thread (D3).
"""

import json
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from smolreader.model import Article, Extraction, NoArticle, UrlKey
from smolreader.text import clean_line, clean_text

if TYPE_CHECKING:
    from smolreader.fetch import Page

TIMEOUT_S = 60.0
MIN_WORDS = 50
UNREADABLE: Literal["too_little_text"] = "too_little_text"
"""The child crashed or was too slow. Change this when `NoArticle` has a reason for it."""

_HTML = ("text/html", "application/xhtml+xml")
_POLL_S = 0.05
_BOMS = ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))
_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([\w:.-]+)""", re.IGNORECASE)
_META_SEARCH_BYTES = 4096
# Browsers read these two as windows-1252. With the real ones, the curly quotes of old pages become control codes.
_WINDOWS = {"iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii"}
# A feed entry is only the article, so no part of it is clutter.
_FEED_OPTIONS = {
    "content_selector": "body",
    "remove_low_scoring": False,
    "remove_partial_selectors": False,
    "remove_content_patterns": False,
}


class Cancelled(Exception):
    pass


def extract(
    page: Page, key: UrlKey, cancel: threading.Event, timeout_s: float = TIMEOUT_S, title: str = ""
) -> Extraction:
    """`title` is for a page that does not name itself."""
    if page.media_type not in _HTML:
        return NoArticle("not_html")
    return _extract(decode(page.body, page.charset), {}, key, page.url, title, cancel, timeout_s)


def extract_feed(
    html: str, key: UrlKey, url: str, title: str, cancel: threading.Event, timeout_s: float = TIMEOUT_S
) -> Extraction:
    """`html` is the article text from a feed entry."""
    return _extract(html, _FEED_OPTIONS, key, url, title, cancel, timeout_s)


def decode(body: bytes, charset: str | None) -> str:
    for bom, name in _BOMS:
        if body.startswith(bom):
            return body.decode(name, errors="replace")
    in_page = _META_CHARSET.search(body[:_META_SEARCH_BYTES])
    for name in (charset, in_page and in_page[1].decode("ascii", errors="replace")):
        if not name:
            continue
        try:
            return body.decode("cp1252" if name.lower() in _WINDOWS else name, errors="replace")
        except LookupError, ValueError:
            continue
    try:
        return body.decode()
    except UnicodeDecodeError:
        return body.decode("cp1252", errors="replace")


def _extract(
    html: str, options: dict[str, Any], key: UrlKey, url: str, title: str, cancel: threading.Event, timeout_s: float
) -> Extraction:
    request = json.dumps({"html": html, "url": url, "options": options}).encode()
    try:
        found = json.loads(_run_child(request, cancel, timeout_s))
    except TimeoutError, ValueError:
        return NoArticle(UNREADABLE)
    if found["words"] < MIN_WORDS:
        return NoArticle("too_little_text")
    return Article(
        key=key,
        url=url,
        title=clean_line(found["title"]) or clean_line(title) or url,
        author=clean_line(found["author"]) or None,
        published=_date(clean_line(found["published"])) or None,
        markdown=clean_text(found["markdown"]).strip("\n"),
        words=found["words"],
    )


def _run_child(request: bytes, cancel: threading.Event, timeout_s: float) -> bytes:
    """A child that crashes gives no output."""
    deadline = time.monotonic() + timeout_s
    # Without -I, Python can import a json.py from the folder that you are in.
    command = [sys.executable, "-I", "-m", "smolreader.extract"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        unsent: bytes | None = request
        try:
            while True:
                try:
                    return child.communicate(unsent, timeout=_POLL_S)[0]
                except subprocess.TimeoutExpired:
                    unsent = None
                if cancel.is_set():
                    raise Cancelled
                if time.monotonic() > deadline:
                    raise TimeoutError
        finally:
            child.kill()


def _date(text: str) -> str:
    try:
        return datetime.fromisoformat(text).date().isoformat()
    except ValueError:
        return text


def _child() -> None:
    from pydefuddle import defuddle  # Slow to import, and only the child needs it.

    request = json.load(sys.stdin.buffer)
    result = defuddle(request["html"], request["url"], **request["options"])
    found = {
        "title": result.title,
        "author": result.author,
        "published": result.published,
        "markdown": result.markdown,
    }
    # A page can hold half of a character pair, which no file can store.
    valid = {name: text.encode(errors="replace").decode() for name, text in found.items()}
    json.dump({**valid, "words": result.word_count}, sys.stdout)


if __name__ == "__main__":
    _child()
