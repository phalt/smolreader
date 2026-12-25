"""Reads and saves articles from a real HTTP server on this computer, with the API and with the real command."""

import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smolreader.api import read_article
from smolreader.extract import Cancelled
from smolreader.fetch import Fetcher
from smolreader.model import Article, Highlight, NoArticle
from smolreader.store.drafts import Drafts, Link
from smolreader.urls import url_key

ARTICLE_HTML = (Path(__file__).parent / "fixtures" / "article.html").read_bytes()
FEED_HTML = "<p>" + "feed " * 60 + "</p>"
HN = Link("Hacker News", "https://news.ycombinator.com/item?id=1")
LOBSTERS = Link("Lobsters", "https://lobste.rs/s/abc")


class Handler(BaseHTTPRequestHandler):
    seen: list[str] = []

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        self.seen.append(self.path)
        match self.path:
            case "/enough":
                self.reply(200, "text/html; charset=utf-8", ARTICLE_HTML)
            case "/moved":
                self.send_response(301)
                self.send_header("Location", "/enough")
                self.send_header("Content-Length", "0")
                self.end_headers()
            case "/pdf":
                self.reply(200, "application/pdf", b"%PDF")
            case "/short":
                self.reply(200, "text/html", b"<p>Please turn on JavaScript.</p>")
            case _:
                self.reply(404, "text/html", ARTICLE_HTML)

    def reply(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def fetcher() -> Iterator[Fetcher]:
    with Fetcher(max_bytes=len(ARTICLE_HTML)) as fetcher:
        yield fetcher


def test_a_page_with_no_article_gives_the_reason(site, fetcher, tmp_path):
    def read(url: str, feed_html: str | None = None):
        return read_article(url, fetcher=fetcher, data_dir=tmp_path, feed_html=feed_html)

    assert read(f"{site}/missing") == NoArticle("blocked")
    assert read(f"{site}/pdf") == NoArticle("not_html")
    assert read(f"{site}/short") == NoArticle("too_little_text")
    assert read("http://127.0.0.1:1/") == NoArticle("unreachable")
    assert read(f"{site}/missing", feed_html="<p>Read more</p>") == NoArticle("blocked")
    with Fetcher(max_bytes=10) as small:
        assert read_article(f"{site}/enough", fetcher=small, data_dir=tmp_path) == NoArticle("too_big")
    assert list(tmp_path.iterdir()) == []


def test_the_feed_text_replaces_a_page_with_no_article(site, fetcher, tmp_path):
    url = f"{site}/short"
    found = read_article(url, fetcher=fetcher, data_dir=tmp_path, title="From the feed", feed_html=FEED_HTML)
    assert isinstance(found, Article)
    assert (found.title, found.url, found.markdown) == ("From the feed", url, ("feed " * 60).strip())


def test_a_page_with_an_article_wins_over_the_feed_text(site, fetcher, tmp_path):
    found = read_article(f"{site}/enough", fetcher=fetcher, data_dir=tmp_path, feed_html=FEED_HTML)
    assert isinstance(found, Article) and found.title == "Why SQLite is enough"


def test_an_open_article_comes_from_the_draft(site, fetcher, tmp_path):
    url = f"{site}/moved"
    first = read_article(url, fetcher=fetcher, data_dir=tmp_path, links=[HN])
    assert isinstance(first, Article)
    assert (first.key, first.url) == (url_key(url), f"{site}/enough")
    requests = len(Handler.seen)
    assert read_article(url, fetcher=fetcher, data_dir=tmp_path, links=[LOBSTERS]) == first
    assert len(Handler.seen) == requests
    draft = Drafts(tmp_path).load(first.key)
    assert draft is not None and draft.links == (HN, LOBSTERS)


def test_a_cancel_leaves_no_draft(site, fetcher, tmp_path):
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        read_article(f"{site}/enough", fetcher=fetcher, data_dir=tmp_path, cancel=cancel)
    assert list(tmp_path.iterdir()) == []


class Terminal:
    """Runs the real command with its own home folder."""

    def __init__(self, home: Path) -> None:
        self.home = home
        self.vault = home / "Documents" / "Second Brain"
        self.vault.mkdir(parents=True)
        self.config = home / ".config" / "smolreader" / "config.toml"
        self.config.parent.mkdir(parents=True)
        self.config.write_text('vault = "~/Documents/Second Brain"\nfolder = "Reading/Articles"\n')

    def save(self, url: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        command = [Path(sys.executable).with_name("smolreader"), "save", url]
        environment = os.environ | {"HOME": str(self.home)}
        return subprocess.run(command, capture_output=True, text=True, env=environment, cwd=cwd or self.home)

    def files(self) -> list[Path]:
        return [path for path in self.vault.rglob("*") if path.is_file()]


@pytest.fixture
def terminal(tmp_path: Path) -> Terminal:
    return Terminal(tmp_path)


def test_save_prints_the_path_of_the_file(site, terminal):
    result = terminal.save(f"{site}/enough")
    path = terminal.vault / "Reading" / "Articles" / f"{date.today()} Why SQLite is enough.md"
    assert (result.returncode, result.stdout, result.stderr) == (0, f"{path}\n", "")
    assert terminal.files() == [path]
    text = path.read_text()
    assert text.startswith(f'---\ntitle: "Why SQLite is enough"\nurl: "{site}/enough"\nauthor: "Jo Bloggs"\n')
    assert "\n## Article\n\nI have shipped the same boring database" in text
    assert text.endswith('PRAGMA journal_mode=WAL")\n```\n')


def test_save_again_after_a_highlight_and_after_an_edit(site, terminal):
    url = f"{site}/enough"
    terminal.save(url)
    [path] = terminal.files()
    drafts = Drafts(terminal.home / ".local" / "share" / "smolreader")
    limit = Highlight("a", 1, 57, 101, "Writes from many machines are the real limit", "Steal this.")
    drafts.save_highlights(url_key(url), [limit])
    assert terminal.save(url).stdout == f"{path}\n"
    assert "==Writes from many machines are the real limit==" in path.read_text()

    path.write_text(path.read_text() + "\nMy own words.\n")
    edited = path.read_text()
    drafts.save_note(url_key(url), "A late note.")
    assert terminal.save(url).stdout == f"{path}\n"
    assert path.read_text() == f"{edited}\n## Added {date.today()}\n\n### Notes\n\nA late note.\n"
    assert terminal.files() == [path]


def test_save_does_not_run_python_files_from_the_current_folder(site, terminal, tmp_path):
    folder = tmp_path / "downloads"
    folder.mkdir()
    (folder / "json.py").write_text("raise SystemExit('this file ran')")
    assert terminal.save(f"{site}/enough", cwd=folder).returncode == 0


def test_a_problem_prints_one_line(site, terminal):
    def error(url: str) -> str:
        result = terminal.save(url)
        assert (result.returncode, result.stdout) == (1, "")
        return result.stderr

    assert error(f"{site}/missing") == f"Blocked: {site}/missing\n"
    assert error(f"{site}/short") == f"No article text: {site}/short\n"
    assert error("example.com/a") == "Not a web address: example.com/a\n"
    terminal.config.write_text('vault = "~/Documents/Second Brian"\n')
    assert error(f"{site}/enough") == f"No vault folder: {terminal.home}/Documents/Second Brian\n"
    terminal.config.unlink()
    assert error(f"{site}/enough") == f"No config file: {terminal.config}\n"
    assert terminal.files() == []
