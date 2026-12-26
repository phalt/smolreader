import pytest

from smolreader.urls import is_web_url, url_key, web_address


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("http://example.com/a", "https://example.com/a"),
        ("https://www.example.com/a", "https://EXAMPLE.com/a"),
        ("https://example.com:443/a/", "http://example.com:80/a#top"),
        ("https://example.com", "https://example.com/"),
        ("https://example.com/a?utm_source=hn&UTM_Medium=x&fbclid=1&id=2", "https://example.com/a?id=2"),
        ("https://example.com/a?b=2&a=1", "https://example.com/a?a=1&b=2"),
        ("https://example.com/a?q=x+y", "https://example.com/a?q=x%20y"),
        ("https://youtu.be/YgsgyhA4LpU?t=10", "https://www.youtube.com/watch?v=YgsgyhA4LpU&list=abc"),
        ("https://m.youtube.com/shorts/YgsgyhA4LpU", "https://youtube.com/watch?v=YgsgyhA4LpU"),
        ("https://arxiv.org/pdf/2401.01234v2.pdf", "https://arxiv.org/abs/2401.01234v2"),
        ("https://arxiv.org/pdf/2401.01234", "http://www.arxiv.org/abs/2401.01234"),
    ],
)
def test_two_addresses_of_one_page_match(first, second):
    assert url_key(first) == url_key(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("https://example.com/a", "https://example.com/A"),
        ("https://example.com/a", "https://blog.example.com/a"),
        ("https://example.com/a", "https://example.com:8080/a"),
        ("https://news.ycombinator.com/item?id=1", "https://news.ycombinator.com/item?id=2"),
        ("https://github.com/a/b?ref=main", "https://github.com/a/b?ref=dev"),
        ("https://example.com/a?x=1&x=2", "https://example.com/a?x=2&x=1"),
        ("https://example.com/a?x=", "https://example.com/a"),
        ("https://youtu.be/YgsgyhA4LpU", "https://youtu.be/ygsgyhA4LpU"),
        ("https://www.youtube.com/@one", "https://www.youtube.com/@two"),
        ("https://arxiv.org/abs/2401.01234v1", "https://arxiv.org/abs/2401.01234v2"),
    ],
)
def test_two_pages_differ(first, second):
    assert url_key(first) != url_key(second)


@pytest.mark.parametrize("url", ["https://example.com", "http://example.com:8080/a?b=c", "https://bücher.example/"])
def test_web_addresses(url):
    assert is_web_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "example.com",
        "/a",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "ftp://example.com",
        "https://",
        "https://a:b",
    ]
    + ["https://[bad", "obsidian://open?vault=x"],
)
def test_other_addresses(url):
    assert not is_web_url(url)


@pytest.mark.parametrize(
    ("typed", "address"),
    [
        ("example.com", "https://example.com"),
        (" example.com/feed?a=b \n", "https://example.com/feed?a=b"),
        ("localhost:8080/feed", "https://localhost:8080/feed"),
        ("http://example.com", "http://example.com"),
        ("https://example.com/a", "https://example.com/a"),
    ],
)
def test_what_a_person_typed_is_an_address(typed, address):
    assert web_address(typed) == address


@pytest.mark.parametrize(
    "typed",
    ["", "  ", "hacker news", "a\tb.example", "https://a.example/\x1b[31m", "file:///etc/passwd", "ftp://a.example"]
    + ["feed://a.example/rss", "javascript:alert(1)", "mailto:jo@a.example", "jo@a.example", "https://", "/feed"],
)
def test_what_a_person_typed_is_not_an_address(typed):
    assert web_address(typed) is None
