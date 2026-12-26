from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smolreader.adding import Found, NotFound
from smolreader.api import Reader, SitesError
from smolreader.lists import Place
from tests.e2e.sites import Web, home_page, rss, serve

NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)


@pytest.fixture
def web() -> Iterator[Web]:
    with serve() as web:
        yield web


@pytest.fixture
def reader(tmp_path: Path) -> Reader:
    return open_reader(tmp_path)


def open_reader(home: Path, at: datetime = NOW) -> Reader:
    return Reader(home / "config", home / "data", lambda: at)


def find(reader: Reader, address: str) -> Found:
    found = reader.discover(address)
    assert isinstance(found, Found), found
    return found


def add(reader: Reader, address: str, name: str = "", tag: str = "") -> None:
    found = find(reader, address)
    reader.add(found, name or found.site.name, tag or found.site.tag)


def titles(reader: Reader, site_id: str) -> list[str]:
    return [entry.title for entry in reader.listing(Place("site", "", site_id)).entries]


def test_the_address_of_a_feed(web, reader):
    web.pages["/feed"] = rss("A Quiet Blog", *"abcdefg")
    found = find(reader, f" {web.url}/feed ")
    assert (found.site.name, found.site.tag, found.site.url) == ("A Quiet Blog", "AQB", f"{web.url}/feed")
    assert (found.titles, found.others) == (tuple("abcde"), ())
    assert web.asked == ["/feed"]


def test_a_page_that_names_two_feeds_asks_only_for_the_first(web, reader):
    web.pages |= {"/": home_page("news", "/comments"), "/news": rss("News", "a"), "/comments": rss("Comments", "b")}
    found = find(reader, web.url)
    assert (found.site.url, found.titles, found.others) == (f"{web.url}/news", ("a",), (f"{web.url}/comments",))
    assert web.asked == ["/", "/news"]


def test_the_first_feed_that_works(web, reader):
    web.pages |= {"/": home_page("/gone", "/page", "/news", "/more"), "/page": home_page(), "/news": rss("News")}
    web.broken.add("/gone")
    found = find(reader, web.url)
    assert (found.site.url, found.others) == (f"{web.url}/news", (f"{web.url}/more",))


def test_a_feed_with_no_articles(web, reader):
    web.pages["/feed"] = rss("Empty")
    assert find(reader, f"{web.url}/feed").titles == ()
    add(reader, f"{web.url}/feed")
    assert titles(reader, "empty") == []


def test_why_there_is_no_feed(web, reader):
    web.pages |= {"/page": home_page(), "/": home_page("/gone", "/page")}
    web.broken |= {"/gone", "/shut"}
    assert reader.discover("not a site") == NotFound("Not a web address")
    assert reader.discover(f"{web.url}/page") == NotFound("No feed found")
    assert reader.discover(f"{web.url}/shut") == NotFound("HTTP 503")
    assert reader.discover(web.url) == NotFound("HTTP 503")
    dead = reader.discover("http://127.0.0.1:1/")
    assert isinstance(dead, NotFound) and "refused" in dead.message


def test_a_site_that_you_have(web, reader):
    web.pages |= {"/": home_page("/feed", "/comments"), "/feed": rss("Blog", "a"), "/comments": rss("Comments", "b")}
    add(reader, web.url)
    web.asked.clear()
    assert reader.discover(f"{web.url}/feed/?utm_source=x") == NotFound("Already added: Blog")
    assert web.asked == []
    assert reader.discover(web.url) == NotFound("Already added: Blog")
    assert find(reader, f"{web.url}/comments").site.name == "Comments"


def test_a_name_from_the_site_is_plain_text(web, reader):
    web.pages["/feed"] = rss("\u202e[red]Old[/red] &lt;b&gt;tea&lt;/b&gt;\n &amp;amp; toast")
    add(reader, f"{web.url}/feed")
    [site] = reader.sites
    assert (site.id, site.name, site.tag) == ("red-old-red-tea-toast", "[red]Old[/red] tea & toast", "RTT")


@pytest.mark.parametrize(
    ("name", "site_id", "tag"),
    [
        ("Hacker News", "hacker-news", "HN"),
        ("Lobsters", "lobsters", "L"),
        ("Paul Writes Software Every Day", "paul-writes-software-every-day", "PWS"),
        ("Simon Willison's Weblog", "simon-willison-s-weblog", "SWW"),
        ("the — café", "the-cafe", "TC"),
        ("ßeta", "eta", "S"),
        ("日本の本", "127-0-0-1", "日"),
        ("★", "127-0-0-1", "1"),
        ("", "127-0-0-1", "1"),
        ("w" * 300, "w" * 40, "W"),
    ],
)
def test_the_id_and_the_tag_come_from_the_name(web, reader, name, site_id, tag):
    web.pages["/feed"] = rss(name)
    found = find(reader, f"{web.url}/feed")
    assert (found.site.id, found.site.tag) == (site_id, tag)
    assert found.site.name == (name or "127.0.0.1")


def test_sites_with_one_name_get_their_own_ids_and_tags(web, tmp_path, reader):
    for number in range(4):
        web.pages |= {f"/{number}": rss("Lobsters", f"L{number}"), f"/hn/{number}": rss("Hacker News")}
        add(reader, f"{web.url}/{number}")
        add(reader, f"{web.url}/hn/{number}")
    assert [(site.id, site.tag) for site in reader.sites[::2]] == [
        ("lobsters", "L"),
        ("lobsters-2", "LO"),
        ("lobsters-3", "LOB"),
        ("lobsters-4", "L"),
    ]
    assert [site.tag for site in reader.sites[1::2]] == ["HN", "HNE", "HN", "HN"]
    assert open_reader(tmp_path).sites == reader.sites
    assert titles(reader, "lobsters-3") == ["L2"]


def test_the_id_follows_the_name_that_you_give(web, reader):
    web.pages["/feed"] = rss("Planet", "a")
    site = reader.add(find(reader, f"{web.url}/feed"), "  My\x1b[31m Reads ", " MR ")
    assert (site.id, site.name, site.tag) == ("my-reads", "My Reads", "MR")


@pytest.mark.parametrize(("name", "tag"), [("", "B"), (" \t", "B"), ("Blog", ""), ("Blog", "BLOG")])
def test_a_bad_name_or_tag_changes_nothing(web, tmp_path, reader, name, tag):
    web.pages["/feed"] = rss("Blog")
    found = find(reader, f"{web.url}/feed")
    with pytest.raises(SitesError):
        reader.add(found, name, tag)
    assert reader.sites == ()
    assert not (tmp_path / "config").exists()


def test_the_articles_show_at_once_and_the_site_is_not_asked_again(web, tmp_path, reader):
    web.pages["/feed"] = rss("Blog", "a", "b")
    add(reader, f"{web.url}/feed")
    assert titles(reader, "blog") == ["a", "b"]
    assert reader.refresh() == open_reader(tmp_path, NOW + timedelta(minutes=9)).refresh() == 0
    assert web.asked == ["/feed"]
    assert open_reader(tmp_path, NOW + timedelta(minutes=10)).refresh() == 1


def test_a_new_site_does_not_get_the_articles_of_a_site_that_you_removed(web, tmp_path, reader):
    web.pages |= {"/old": rss("Blog", "a"), "/new": rss("Blog", "b")}
    add(reader, f"{web.url}/old")
    (tmp_path / "config" / "sites.toml").unlink()
    again = open_reader(tmp_path)
    add(again, f"{web.url}/new")
    assert again.sites[0].id == "blog"
    assert titles(again, "blog") == ["b"]


def test_a_site_that_you_wrote_in_the_file_while_the_app_runs(web, tmp_path, reader):
    web.pages |= {"/one": rss("Blog", "a"), "/two": rss("Blog", "b")}
    found = find(reader, f"{web.url}/two")
    add(open_reader(tmp_path), f"{web.url}/one")
    assert reader.add(found, "Blog", "B").id == "blog-2"
    assert [site.id for site in open_reader(tmp_path).sites] == ["blog", "blog-2"]
    with pytest.raises(SitesError, match="Already added: Blog"):
        reader.add(found, "Again", "A")
