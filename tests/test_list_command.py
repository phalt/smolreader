"""Runs the real `smolreader` command with its own home folder and a real HTTP server on this computer."""

import json
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest


class Feeds(ThreadingHTTPServer):
    """`feeds` maps a path to its stories: title, link and age in hours. A missing path is a 503."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), FeedHandler)
        self.feeds: dict[str, list[tuple[str, str, int]]] = {}
        self.asked: list[str] = []


class FeedHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        assert isinstance(self.server, Feeds)
        self.server.asked.append(self.path)
        stories = self.server.feeds.get(self.path)
        items = ""
        for title, link, hours in stories or []:
            date = datetime.now(UTC) - timedelta(hours=hours, minutes=5)
            items += f"<item><title>{title}</title><link>{link}</link><pubDate>{date:%a, %d %b %Y %H:%M:%S} +0000"
            items += "</pubDate></item>"
        body = f'<rss version="2.0"><channel>{items}</channel></rss>'.encode()
        self.send_response(503 if stories is None else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server() -> Iterator[Feeds]:
    with Feeds() as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server
        server.shutdown()


@pytest.fixture
def home(tmp_path: Path, server: Feeds) -> Path:
    config = tmp_path / ".config" / "smolreader"
    config.mkdir(parents=True)
    text = ""
    for site_id, name, tag in (("hn", "Hacker News", "HN"), ("lobsters", "Lobsters", "L"), ("blog", "A Blog", "BLG")):
        url = f"http://127.0.0.1:{server.server_port}/{site_id}"
        text += f'[[site]]\nid = "{site_id}"\nname = "{name}"\ntag = "{tag}"\nurl = "{url}"\n\n'
    (config / "sites.toml").write_text(text)
    server.feeds = {
        "/hn": [("Shared &amp; good", "https://a.example/x?utm_source=hn", 2), ("Only HN", "https://a.example/y", 3)],
        "/lobsters": [("Shared and good", "http://www.a.example/x/", 5)],
        "/blog": [("[red]Old[/red] post", "https://b.example/", 24 * 40)],
    }
    return tmp_path


def run(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "smolreader", "list", *args],
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(home), "NO_PROXY": "127.0.0.1"},
    )


def test_shows_each_article_once_with_its_sites(home):
    result = run(home)
    assert result.stdout == "HN L    2h  Shared & good\nHN      3h  Only HN\n"
    assert (result.stderr, result.returncode) == ("", 0)


def test_one_site_shows_its_old_posts(home):
    assert run(home, "--site", "blog").stdout == "BLG   40d  [red]Old[/red] post\n"


def test_json(home):
    first, second = json.loads(run(home, "--json").stdout)
    assert first["url"] == "https://a.example/x?utm_source=hn"
    assert [site["id"] for site in first["sites"]] == ["hn", "lobsters"]
    assert second["title"] == "Only HN"


def test_a_second_run_uses_the_stored_files(home, server):
    first = run(home).stdout
    server.feeds = {}
    assert run(home).stdout == first
    assert sorted(server.asked) == ["/blog", "/hn", "/lobsters"]


def test_a_bad_site_does_not_stop_the_others(home, server):
    del server.feeds["/lobsters"]
    result = run(home)
    assert result.stdout == "HN    2h  Shared & good\nHN    3h  Only HN\n"
    assert (result.stderr, result.returncode) == ("! Lobsters: HTTP 503\n", 0)


def test_messages_for_the_person(home):
    assert run(home, "--site", "x").stderr == "No site 'x'. Sites: hn, lobsters, blog\n"
    sites = home / ".config" / "smolreader" / "sites.toml"
    sites.write_text("[[site]]\n")
    assert run(home).stderr == f"{sites}: site 1: id is missing\n"
    sites.unlink()
    result = run(home)
    assert (result.stderr, result.returncode) == (f"No sites in {sites}\n", 1)
