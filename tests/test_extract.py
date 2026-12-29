import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

from smolreader.extract import Cancelled, decode, extract, extract_feed, main_address
from smolreader.fetch import Page
from smolreader.model import Article, Extraction, NoArticle, UrlKey

URL = "https://sqlite.example.org/enough"
KEY = UrlKey("sqlite.example.org/enough")
WORDS = " ".join(["word"] * 60)
ARTICLE_HTML = (Path(__file__).parent / "fixtures" / "article.html").read_bytes()
# pydefuddle needs seconds for this one.
BIG_HTML = b"<article>" + f"<p>{WORDS} <b>bold</b></p>".encode() * 4000 + b"</article>"


def page(body: bytes, media_type: str = "text/html", charset: str | None = None) -> Page:
    return Page(URL, body, media_type, charset, etag=None, last_modified=None)


def read(page: Page, title: str = "") -> Extraction:
    return extract(page, KEY, threading.Event(), title=title)


def article(extraction: Extraction) -> Article:
    assert isinstance(extraction, Article)
    return extraction


def test_reads_an_article():
    found = article(read(page(ARTICLE_HTML)))
    assert (found.key, found.url, found.title) == (KEY, URL, "Why SQLite is enough")
    assert (found.author, found.published) == ("Jo Bloggs", "2026-12-23")
    assert found.words > 60
    assert found.markdown.startswith("I have shipped the same boring database for nine years.")
    assert "- One file that you can copy.\n- No server that you must patch.\n" in found.markdown
    assert "[list of limits](https://sqlite.example.org/limits)" in found.markdown
    assert found.markdown.endswith('PRAGMA journal_mode=WAL")\n```')


def test_the_title_falls_back_to_the_list_and_then_to_the_address():
    body = f"<p>{WORDS}</p>".encode()
    assert article(read(page(body), title="From\x1b[31m the list")).title == "From the list"
    assert article(read(page(body))).title == URL


def test_a_date_that_is_not_iso_stays_as_text():
    body = f'<meta property="article:published_time" content="Christmas 2026"><p>{WORDS}</p>'.encode()
    assert article(read(page(body))).published == "Christmas 2026"


def test_remote_text_has_no_escape_codes():
    body = f"<title>a\x1b]0;b\x07c</title><p>{WORDS} \x1b[2J\u202eend</p>".encode()
    found = article(read(page(body, charset="utf-8")))
    assert found.title == "ac"
    assert not {"\x1b", "\u202e"} & set(found.markdown)


def test_half_of_a_character_pair_does_not_stop_a_save():
    body = f'<script type="application/ld+json">{{"@type":"Article","headline":"A \\ud83d"}}</script><p>{WORDS}</p>'
    assert article(read(page(body.encode()))).title.encode()


@pytest.mark.parametrize("media_type", ["application/pdf", "text/plain", "image/png", ""])
def test_not_html(media_type):
    assert read(page(ARTICLE_HTML, media_type)) == NoArticle("not_html")


def test_xhtml_is_html():
    article(read(page(ARTICLE_HTML, "application/xhtml+xml")))


MENU = "<ul>" + "".join(f'<li><a href="/{n}">Product {n}</a> <i>new</i>' for n in range(40)) + "</ul>"


@pytest.mark.parametrize("name", ['class="nav"', 'class="wide NavBar"', 'id="menu"', 'id="main-menu"'])
def test_an_article_does_not_start_with_the_menu_of_the_site(name):
    body = f'<table width="100%"><tr><td><a href="/">Home</a><td><div {name}>{MENU}</div></table><pre>{WORDS}</pre>'
    markdown = article(read(page(body.encode()))).markdown
    assert "Product" not in markdown
    assert WORDS in markdown


@pytest.mark.parametrize(
    "block",
    [
        f'<div class="nav"><p>{WORDS} <a href="/1">a</a> <a href="/2">b</a> <a href="/3">c</a></p></div>',
        f'<div class="navy">{MENU}</div>',
        f'<div class="nav"><a href="/1">{WORDS}</a> <a href="/2">{WORDS}</a></div>',
    ],
    ids=["mostly text", "other name", "two links"],
)
def test_a_block_that_is_not_a_menu_stays(block):
    body = f'<table width="100%"><tr><td>{block}</table><pre>{WORDS}</pre>'
    assert "[" in article(read(page(body.encode()))).markdown


def test_too_little_text():
    assert read(page(b"<p>" + b"word " * 49 + b"</p>")) == NoArticle("too_little_text")
    article(read(page(b"<p>" + b"word " * 50 + b"</p>")))


def test_a_child_that_crashes_is_unreadable(monkeypatch):
    monkeypatch.setattr(sys, "executable", shutil.which("false"))
    assert read(page(ARTICLE_HTML)) == NoArticle("unreadable")


def test_a_slow_page_is_unreadable():
    started = time.monotonic()
    assert extract(page(BIG_HTML), KEY, threading.Event(), timeout_s=0.2) == NoArticle("unreadable")
    assert time.monotonic() - started < 1


# Only Python 3.14.0 can fail this: its communicate() does not send the rest of the input after a timeout.
def test_a_page_larger_than_the_pipe_loads():
    body = b"<article>" + f"<p>{WORDS}</p>".encode() * 1000 + b"</article>"
    assert len(body) > 300_000
    article(extract(page(body), KEY, threading.Event(), timeout_s=10))


def test_cancel_stops_the_child():
    cancel = threading.Event()
    threading.Timer(0.3, cancel.set).start()
    started = time.monotonic()
    with pytest.raises(Cancelled):
        extract(page(BIG_HTML), KEY, cancel)
    assert time.monotonic() - started < 1


def test_does_not_run_python_files_from_the_current_folder(tmp_path, monkeypatch):
    (tmp_path / "json.py").write_text("raise SystemExit('this file ran')")
    monkeypatch.chdir(tmp_path)
    article(read(page(ARTICLE_HTML)))


SMART = "“café” costs 5 €"


@pytest.mark.parametrize(
    ("body", "charset"),
    [
        (SMART.encode(), "utf-8"),
        (SMART.encode(), None),
        (SMART.encode(), "no-such-charset"),
        (SMART.encode(), "hex"),
        (SMART.encode("cp1252"), None),
        (SMART.encode("cp1252"), "ISO-8859-1"),
        (SMART.encode("utf-16"), None),
        (SMART.encode("utf-8-sig"), "iso-8859-1"),
        (b'<meta charset="iso-8859-15">' + SMART.replace("“", "").replace("”", "").encode("iso-8859-15"), None),
        (b'<meta http-equiv="Content-Type" content="text/html; charset=windows-1252">' + SMART.encode("cp1252"), None),
        (b'<meta charset="koi8-r">' + SMART.encode(), "utf-8"),
        (b'<meta charset="made-up">' + SMART.encode(), None),
    ],
)
def test_charsets(body, charset):
    assert decode(body, charset).endswith((SMART, "café costs 5 €"))


def test_one_bad_byte_does_not_change_the_charset():
    assert decode(SMART.encode() + b"\xff", "utf-8") == SMART + "\N{REPLACEMENT CHARACTER}"


def test_a_feed_entry_keeps_all_its_text():
    html = f'<ul><li>one</li><li>two</li></ul><p>{WORDS}</p><p><a href="/b">Related</a></p>'
    found = article(extract_feed(html, KEY, URL, "From the feed", threading.Event()))
    assert found.title == "From the feed"
    assert found.markdown == f"- one\n- two\n\n{WORDS}\n\n[Related](https://sqlite.example.org/b)"


def test_a_feed_entry_keeps_a_block_with_the_name_of_a_menu():
    found = article(extract_feed(f'<div class="nav">{MENU}</div>', KEY, URL, "", threading.Event()))
    assert "Product 39" in found.markdown


def test_a_short_feed_entry_is_too_little_text():
    assert extract_feed("<p>Read more</p>", KEY, URL, "", threading.Event()) == NoArticle("too_little_text")


@pytest.mark.parametrize(
    ("link", "address"),
    [
        ("", "https://a.example/post?id=1"),
        ('<link rel="canonical" href="/post">', "https://a.example/post"),
        ("<LINK href='https://a.example/p?a=1&amp;b=2' REL=canonical>", "https://a.example/p?a=1&b=2"),
        ('<link rel="canonical" href="https://b.example/post">', "https://a.example/post?id=1"),
        ('<link rel="canonical" href="http://[::1">', "https://a.example/post?id=1"),
        ('<link rel="canonical" href="/first"><link rel="canonical" href="/last">', "https://a.example/first"),
        ('<link rel="canonical" href="/?p=5">', "https://a.example/?p=5"),
        ('<link rel="stylesheet" href="/style.css">', "https://a.example/post?id=1"),
        ('<link rel="canonical" href="https://a.example/">', None),
    ],
)
def test_main_address(link, address):
    found = Page("https://a.example/post?id=1", link.encode(), "text/html", None, None, None)
    assert main_address(found, "https://a.example/old") == address


def test_a_dead_article_that_redirects_to_the_home_page_has_no_main_address():
    home = Page("https://a.example/", b"", "text/html", None, None, None)
    assert main_address(home, "https://a.example/dead") is None
    assert main_address(home, "https://a.example") == "https://a.example/"
