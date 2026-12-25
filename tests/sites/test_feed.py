"""The fixtures are real replies from 2026-12-25. `bubbles.xml` is cut to 5 stories."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from smolreader.fetch import Page
from smolreader.model import Sighting, Site
from smolreader.sites.feed import FeedError, parse_feed

FIXTURES = Path(__file__).parent.parent / "fixtures"
NOW = datetime(2026, 12, 25, 14, 30, tzinfo=UTC)


def parse(body: bytes, limit: int = 30, charset: str | None = None) -> tuple[Sighting, ...]:
    page = Page("https://site.example/feed.xml", body, "application/xml", charset, None, None)
    return parse_feed(page, Site("site", "Site", "S", page.url, limit), NOW)


def rss(item: str) -> bytes:
    return f'<rss version="2.0"><channel><title>x</title><item>{item}</item></channel></rss>'.encode()


def test_hacker_news():
    found = parse((FIXTURES / "hackernews.xml").read_bytes())
    assert len(found) == 30
    assert [s.rank for s in found] == list(range(1, 31))
    first = found[0]
    assert first.title == "Ruby 4.1.0 Released"
    assert first.url == "https://www.ruby-lang.org/en/news/2026/12/25/ruby-4-1-0-released/"
    assert first.discussion_url == "https://news.ycombinator.com/item?id=51049178"
    assert first.posted_at == datetime(2026, 12, 25, 13, 10, 21, tzinfo=UTC)
    assert {s.feed_html for s in found} == {None}


def test_lobsters_time_zone_and_discussion():
    found = parse((FIXTURES / "lobsters.xml").read_bytes())
    assert len(found) == 25
    assert found[0].posted_at == datetime(2026, 12, 24, 20, 11, 52, tzinfo=UTC)
    assert found[0].discussion_url == "https://lobste.rs/s/4fbd1w/backdoor_upstream_anacron_since_dec_2025"


def test_bubbles_takes_the_discussion_link_out_of_the_text():
    found = parse((FIXTURES / "bubbles.xml").read_bytes())
    assert found[0].url == "https://marius.ink/p/lets-use-signal"
    assert found[0].discussion_url == "https://bubbles.town/entry/44845091"
    assert found[0].feed_html is not None and found[0].feed_html.startswith("<p>One of my goals")
    assert all(s.discussion_url and "Open on Bubbles" not in (s.feed_html or "") for s in found)


def test_a_blog():
    found = parse((FIXTURES / "paulwrites.xml").read_bytes())
    assert len(found) == 20
    assert found[0].title == "I'm making a game!"
    assert found[0].feed_html is not None and found[0].discussion_url is None


def test_limit():
    assert len(parse((FIXTURES / "hackernews.xml").read_bytes(), limit=3)) == 3


@pytest.mark.parametrize(
    ("source", "title"),
    [
        ("Generics &lt;T&gt; in Go", "Generics <T> in Go"),
        ("A &lt;b&gt;bold&lt;/b&gt; move", "A bold move"),
        ("AT&amp;amp;T", "AT&T"),
        ("[red]Alert[/red]", "[red]Alert[/red]"),
        ("Two\n   lines", "Two lines"),
        ("&lt;b&gt;&amp;#27;]0;owned&amp;#7;Title&lt;/b&gt;", "]0;ownedTitle"),
        ("", "site.example/a"),
    ],
)
def test_titles_are_plain_text(source, title):
    assert parse(rss(f"<title>{source}</title><link>/a</link>"))[0].title == title


def test_skips_an_entry_that_has_no_web_address():
    assert parse(rss("<title>a</title>")) == ()
    assert parse(rss("<title>a</title><link>javascript:alert(1)</link>")) == ()
    assert parse(rss("<title>a</title><link>https://[bad</link>")) == ()


@pytest.mark.parametrize("date", ["", "<pubDate>soon</pubDate>", "<pubDate>Fri, 01 Jan 2099 00:00:00 GMT</pubDate>"])
def test_no_date_or_a_future_date_is_now(date):
    assert parse(rss(f"<title>a</title><link>/a</link>{date}"))[0].posted_at == NOW


def test_one_link_twice_is_one_sighting():
    item = "<title>{}</title><link>https://a.example/x{}</link>"
    found = parse(rss(item.format("first", "") + "</item><item>" + item.format("second", "?utm_source=rss")))
    assert [(s.title, s.rank) for s in found] == [("first", 1)]


def test_uses_the_charset_of_the_reply():
    body = rss("<title>café</title><link>/a</link>").decode().encode("iso-8859-1")
    assert parse(body, charset="iso-8859-1")[0].title == "café"


@pytest.mark.parametrize("body", [b"", b"<html><body>Please wait</body></html>", b"https://news.ycombinator.com/rss"])
def test_a_page_that_is_not_a_feed(body):
    with pytest.raises(FeedError):
        parse(body)


def test_an_empty_feed_has_no_stories():
    assert parse(b'<rss version="2.0"><channel><title>x</title></channel></rss>') == ()
