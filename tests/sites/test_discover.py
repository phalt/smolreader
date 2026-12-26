import time

import pytest

from smolreader.fetch import Page
from smolreader.sites.discover import feed_links

RSS = 'rel="alternate" type="application/rss+xml"'


def links(head: str, url: str = "https://a.example/blog/") -> tuple[str, ...]:
    return feed_links(Page(url, head.encode(), "text/html", None, None, None))


def test_two_feeds_in_the_order_of_the_page():
    head = f'<link {RSS} href="https://a.example/feed"><link {RSS} title="Comments" href="https://a.example/comments">'
    assert links(head) == ("https://a.example/feed", "https://a.example/comments")


def test_the_home_page_of_lobsters():
    """Its real tags on 2026-12-26. Each tag goes over more than one line."""
    head = """<link rel="alternate" type="application/rss+xml"
      title="RSS 2.0" href="https://lobste.rs/rss">
<link rel="alternate" type="application/rss+xml"
      title="Comments - RSS 2.0"
      href="https://lobste.rs/comments.rss">"""
    assert links(head, "https://lobste.rs") == ("https://lobste.rs/rss", "https://lobste.rs/comments.rss")


@pytest.mark.parametrize(
    ("tag", "feed"),
    [
        (f"<link {RSS} href=feed.xml>", "https://a.example/blog/feed.xml"),
        (f'<link {RSS} href="//b.example/feed"/>', "https://b.example/feed"),
        (f'<link {RSS} href="/feed"><base href="https://b.example/">', "https://b.example/feed"),
        (f'<base target="_top"><base href="/x/"><link {RSS} href="feed">', "https://a.example/x/feed"),
        ("<LINK REL='home Alternate' TYPE='Application/Atom+XML; charset=utf-8' HREF='/a'>", "https://a.example/a"),
        ('<link rel="alternate" type="application/rdf+xml" href="/a?b=1&amp;c=2">', "https://a.example/a?b=1&c=2"),
        (f'<link {RSS} href=" /a\n\x1b[31m">', "https://a.example/a"),
    ],
)
def test_the_address_of_a_feed(tag, feed):
    assert links(tag) == (feed,)


@pytest.mark.parametrize(
    "head",
    [
        "",
        '<link rel="stylesheet" type="application/rss+xml" href="/a">',
        '<link rel="alternate" type="application/json" href="/a">',
        '<link rel="alternate" hreflang="fr" href="/fr">',
        f"<link {RSS}>",
        f'<link {RSS} href="">',
        f'<link {RSS} href="javascript:alert(1)">',
        f'<link {RSS} href="https://[bad">',
        f'<!-- <link {RSS} href="/a"> -->',
        f"<script>x = '<link {RSS} href=\"/a\">'</script>",
    ],
)
def test_no_feed(head):
    assert links(head) == ()


def test_one_feed_twice_is_one_feed_and_a_page_gives_ten():
    assert links(f'<link {RSS} href="/a"><link {RSS} href="http://www.a.example/a/">') == ("https://a.example/a",)
    many = "".join(f'<link {RSS} href="/{number}">' for number in range(50))
    assert links(many) == tuple(f"https://a.example/{number}" for number in range(10))


@pytest.mark.parametrize("piece", ["<", "<a", "<!", "<![", "<!--", "</", "&", '<link rel="', "<script>", "\x00\xff"])
def test_a_large_broken_page_does_not_stop_the_app(piece):
    started = time.monotonic()
    assert links(piece * 200_000) == ()
    assert time.monotonic() - started < 5
