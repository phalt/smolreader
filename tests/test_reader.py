"""Drives `Reader` over many days, with a real HTTP server on this computer."""

import threading
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smolreader.api import Reader
from smolreader.urls import url_key

START = datetime(2026, 12, 25, 12, tzinfo=UTC)
DAY = timedelta(days=1)


class Site(ThreadingHTTPServer):
    """One feed. `stories` maps a title to its date."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.stories: dict[str, datetime] = {}
        self.status = 200
        self.etag: str | None = '"1"'
        self.asked: list[str | None] = []
        self.before_reply: Callable[[], object] = lambda: None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        site = self.server
        assert isinstance(site, Site)
        sent = self.headers.get("If-None-Match")
        site.asked.append(sent)
        status, etag, stories = site.status, site.etag, dict(site.stories)
        site.before_reply()
        items = "".join(
            f"<item><title>{title}</title><link>https://a.example/{title}</link>"
            f"<pubDate>{date:%a, %d %b %Y %H:%M:%S} +0000</pubDate></item>"
            for title, date in stories.items()
        )
        body = f'<rss version="2.0"><channel>{items}</channel></rss>'.encode() if status == 200 else b""
        if status == 200 and sent and sent == etag:
            status, body = 304, b""
        self.send_response(status)
        if etag:
            self.send_header("ETag", etag)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def site() -> Iterator[Site]:
    with Site() as site:
        threading.Thread(target=site.serve_forever, daemon=True).start()
        yield site
        site.shutdown()


@pytest.fixture
def reader(tmp_path: Path, site: Site) -> Callable[..., Reader]:
    def make(at: datetime = START, limit: int = 30) -> Reader:
        text = (
            f'[[site]]\nid = "s"\nname = "S"\ntag = "S"\nurl = "http://127.0.0.1:{site.server_port}/"\nlimit = {limit}'
        )
        (tmp_path / "sites.toml").write_text(text)
        return Reader(tmp_path, tmp_path / "data", lambda: at)

    return make


def titles(reader: Reader) -> list[str]:
    reader.refresh()
    return [story.sightings[0].title for story in reader.site_stories("s")]


def test_the_site_row_shows_the_live_stories_and_then_the_ones_that_left(site, reader):
    site.stories = {"a": START - 2 * DAY, "b": START - DAY, "c": START}
    assert titles(reader()) == ["a", "b", "c"]
    site.stories, site.etag = {"c": START}, '"2"'
    assert titles(reader(START + DAY)) == ["c", "b", "a"]
    assert {s.key for s in reader(START + DAY).all_stories()} == {url_key(f"https://a.example/{t}") for t in "abc"}


def test_a_story_that_left_goes_after_14_days_when_the_feed_does_not_change(site, reader):
    site.stories = {"a": START}
    titles(reader())
    site.stories, site.etag = {"b": START}, '"2"'
    assert titles(reader(START + DAY)) == ["b", "a"]
    assert titles(reader(START + 60 * DAY)) == ["b"]


def test_asks_for_a_feed_only_when_it_changed(site, reader):
    site.stories = {"a": START}
    assert titles(reader()) == titles(reader(START + DAY)) == ["a"]
    assert site.asked == [None, '"1"']


def test_new_settings_get_the_feed_again(site, reader):
    site.stories = {"a": START, "b": START, "c": START}
    assert titles(reader(limit=1)) == ["a"]
    assert titles(reader(limit=3)) == ["a", "b", "c"]
    assert site.asked == [None, None]


def test_an_etag_that_is_not_ascii_does_not_stop_the_next_refresh(site, reader):
    site.stories, site.etag = {"a": START}, '"caf\xe9"'
    assert titles(reader()) == titles(reader(START + DAY)) == ["a"]


def test_a_story_that_you_put_in_later_during_a_refresh_stays(site, reader):
    site.stories = {"old": START - 40 * DAY}
    titles(reader())
    site.stories, site.etag = {"new": START}, '"2"'
    key = url_key("https://a.example/old")
    second = reader(START + DAY)
    site.before_reply = lambda: second.events.mark("later", key, True, START)
    second.refresh()
    assert key in {s.key for s in second._snapshots.read("s").gone}


def test_two_smolreaders_ask_a_site_once_and_keep_its_stories(site, reader):
    site.stories = {"a": START}
    site.before_reply = lambda: time.sleep(0.2)
    first, second = reader(), reader()
    threads = [threading.Thread(target=r.refresh) for r in (first, second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(site.asked) == 1
    assert titles(second) == ["a"]
