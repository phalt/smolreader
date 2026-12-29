"""Turns a web page into an article. The only module that imports pydefuddle.

pydefuddle runs in a child process, because a cancel can stop a process but not a thread (D3).
"""

import html
import json
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlsplit

from smolreader.model import Article, Extraction, NoArticle, UrlKey
from smolreader.text import clean_line, clean_text
from smolreader.urls import is_web_url

if TYPE_CHECKING:
    from pydefuddle.dom import Document

    from smolreader.fetch import Page

TIMEOUT_S = 60.0
CHILD_LIFE_S = 90
MIN_WORDS = 50

_HTML = ("text/html", "application/xhtml+xml")
_POLL_S = 0.05
_BOMS = ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))
_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([\w:.-]+)""", re.IGNORECASE)
_META_SEARCH_BYTES = 4096
_LINK_TAG = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
_CANONICAL = re.compile(r"""\brel\s*=\s*["']?canonical\b""", re.IGNORECASE)
_HREF = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
# Browsers read these two as windows-1252. With the real ones, the curly quotes of old pages become control codes.
_WINDOWS = {"iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii"}
_MENU_NAME = re.compile(
    r"(?:(?:top|main|site|page|global|primary)[-_]?)?(?:nav|navbar|navigation|menu|menubar)", re.IGNORECASE
)
_MENU_MIN_LINKS = 3
_MENU_MIN_LINK_SHARE = 0.6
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
    entry: str, key: UrlKey, url: str, title: str, cancel: threading.Event, timeout_s: float = TIMEOUT_S
) -> Extraction:
    """`entry` is the article text from a feed entry."""
    return _extract(entry, _FEED_OPTIONS, key, url, title, cancel, timeout_s)


def main_address(page: Page, opened: str) -> str | None:
    """The address that the page gives for itself: its canonical link on the same host, or the end of a redirect.

    A dead article often redirects to the home page. That is None, because it would join all the dead articles.
    """
    address = page.url
    for tag in _LINK_TAG.findall(decode(page.body, page.charset)):
        if _CANONICAL.search(tag) and (href := _HREF.search(tag)):
            canonical = _join(page.url, html.unescape(href[1] or href[2] or href[3] or ""))
            if is_web_url(canonical) and urlsplit(canonical).hostname == urlsplit(page.url).hostname:
                address = canonical
            break
    is_home = urlsplit(address).path in ("", "/") and not urlsplit(address).query
    return None if is_home and urlsplit(opened).path not in ("", "/") else address


def _join(base: str, href: str) -> str:
    try:
        return urljoin(base, href)
    except ValueError:
        return ""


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
    source: str, options: dict[str, Any], key: UrlKey, url: str, title: str, cancel: threading.Event, timeout_s: float
) -> Extraction:
    request = json.dumps({"html": source, "url": url, "options": options}).encode()
    try:
        found = json.loads(_run_child(request, cancel, timeout_s))
    except TimeoutError, ValueError:
        return NoArticle("unreadable")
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
    # A file and not a pipe, because Python 3.14.0 does not send the rest of the input after a timeout.
    with tempfile.TemporaryFile() as stdin:
        stdin.write(request)
        stdin.seek(0)
        with subprocess.Popen(command, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            try:
                while True:
                    try:
                        return child.communicate(timeout=_POLL_S)[0]
                    except subprocess.TimeoutExpired:
                        pass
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


def _remove_menus(document: Document) -> None:
    """pydefuddle keeps some menus that are not a `<nav>`, such as `<div class="nav">` in a table cell."""
    for block in document.query_selector_all("body [class], body [id]"):
        if not any(_MENU_NAME.fullmatch(name) for name in (*block.class_name.split(), block.id)):
            continue
        links = block.get_elements_by_tag_name("a")
        in_links = sum(_letters(link.text_content) for link in links)
        if len(links) >= _MENU_MIN_LINKS and in_links >= _MENU_MIN_LINK_SHARE * (_letters(block.text_content) or 1):
            block.remove()


def _letters(text: str) -> int:
    return len("".join(text.split()))


def _child() -> None:
    # Slow to import.
    from pydefuddle import Defuddle, DefuddleOptions
    from pydefuddle.dom import parse_document

    signal.alarm(CHILD_LIFE_S)  # When the app dies, nothing else stops the child.
    request = json.load(sys.stdin.buffer)
    document = parse_document(request["html"], request["url"])
    if request["options"] != _FEED_OPTIONS:
        _remove_menus(document)
    result = Defuddle(document, url=request["url"], options=DefuddleOptions(**request["options"])).parse()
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
