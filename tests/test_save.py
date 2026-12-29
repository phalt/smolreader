import os
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from smolreader.api import Cancelled, Reader
from smolreader.fetch import MAX_BYTES
from smolreader.model import Article, Highlight, NoArticle
from smolreader.store.drafts import Drafts
from smolreader.urls import url_key
from tests.ollama import answer, closed_port_url, use_ollama

ARTICLE_HTML = (Path(__file__).parent / "fixtures" / "article.html").read_bytes()
FEED_HTML = "<p>" + "feed " * 60 + "</p>"


class Handler(BaseHTTPRequestHandler):
    seen: list[str] = []
    feeds: dict[str, bytes] = {}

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
            case "/a?ref=1" | "/a?ref=2" | "/view?id=1" | "/view?id=2":
                path, _, query = self.path.partition("?")
                text = "The same text. " if path == "/a" else f"The text of {query}. "
                self.reply(200, "text/html", f'<link rel="canonical" href="{path}"><p>{text * 30}</p>'.encode())
            case "/dead-1" | "/dead-2":
                self.send_response(302)
                self.send_header("Location", "/home?short")
                self.send_header("Content-Length", "0")
                self.end_headers()
            case "/pdf":
                self.reply(200, "application/pdf", b"%PDF")
            case "/big":
                self.reply(200, "text/html", b" " * (MAX_BYTES + 1))
            case path if path in self.feeds:
                self.reply(200, "application/rss+xml", self.feeds[path])
            case "/short" | "/home?short":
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
def follow(site: str, tmp_path: Path) -> Callable[..., Reader]:
    def make(*stories: tuple[str, str]) -> Reader:
        items = "".join(
            f"<item><title>From the feed</title><link>{site}{path}</link>"
            f"<comments>https://NAME.example/{path}</comments><description>{escape(text)}</description></item>"
            for path, text in stories
        )
        for name in ("hn", "lobsters"):
            Handler.feeds[f"/{name}.xml"] = (
                f'<rss version="2.0"><channel>{items.replace("NAME", name)}</channel></rss>'.encode()
            )
        config = tmp_path / "config"
        config.mkdir(exist_ok=True)
        (config / "sites.toml").write_text(
            "".join(
                f'[[site]]\nid = "{name}"\nname = "{name}"\ntag = "X"\nurl = "{site}/{name}.xml"\n'
                for name in ("hn", "lobsters")
            )
        )
        reader = Reader(config, tmp_path / "data")
        reader.refresh()
        return reader

    return make


@pytest.fixture
def reader(tmp_path: Path) -> Reader:
    return Reader(tmp_path / "config", tmp_path / "data")


def test_a_page_with_no_article_gives_the_reason(site, reader, tmp_path):
    assert reader.read(f"{site}/missing") == NoArticle("blocked")
    assert reader.read(f"{site}/pdf") == NoArticle("not_html")
    assert reader.read(f"{site}/short") == NoArticle("too_little_text")
    assert reader.read(f"{site}/big") == NoArticle("too_big")
    assert reader.read("http://127.0.0.1:1/") == NoArticle("unreachable")
    assert not (tmp_path / "data").exists()


def test_the_feed_text_replaces_a_page_with_no_article(site, follow):
    reader = follow(("/short", FEED_HTML), ("/missing", "<p>Read more</p>"), ("/enough", FEED_HTML))
    steps = []
    found = reader.read(f"{site}/short", step=steps.append)
    assert [*dict.fromkeys(steps)] == ["getting", "reading"]
    assert isinstance(found, Article)
    assert (found.title, found.url, found.markdown) == ("From the feed", f"{site}/short", ("feed " * 60).strip())
    assert reader.read(f"{site}/missing") == NoArticle("blocked")
    page = reader.read(f"{site}/enough")
    assert isinstance(page, Article) and page.title == "Why SQLite is enough"


def test_the_draft_has_the_discussions_of_the_story(site, follow):
    reader = follow(("/enough", ""))
    found = reader.read(f"{site}/enough")
    assert isinstance(found, Article)
    draft = reader.drafts.load(found.key)
    assert draft is not None and [link.name for link in draft.links] == ["hn", "lobsters"]


def test_two_addresses_of_one_article_share_the_draft_and_the_story(site, follow):
    reader = follow(("/moved", ""), ("/enough", ""))
    assert len(reader.all_stories()) == 2
    first = reader.read(f"{site}/moved")
    assert isinstance(first, Article)
    assert (first.key, first.url) == (url_key(f"{site}/moved"), f"{site}/enough")
    assert len(reader.all_stories()) == 1
    requests = len(Handler.seen)
    assert reader.read(f"{site}/enough") == first
    assert reader.read(f"{site}/moved") == first
    assert len(Handler.seen) == requests


def test_the_second_address_finds_the_draft_in_either_order(site, follow):
    reader = follow(("/enough", ""), ("/moved", ""))
    first = reader.read(f"{site}/enough")
    assert isinstance(first, Article)
    assert reader.read(f"{site}/moved") == first
    requests = len(Handler.seen)
    assert reader.read(f"{site}/moved") == first
    assert len(Handler.seen) == requests
    draft = reader.drafts.load(first.key)
    assert draft is not None and [link.url[-6:] for link in draft.links] == ["enough", "enough", "/moved", "/moved"]


def test_one_canonical_link_joins_only_pages_with_the_same_text(site, follow):
    reader = follow(("/a?ref=1", ""), ("/a?ref=2", ""), ("/view?id=1", ""), ("/view?id=2", ""))
    assert reader.read(f"{site}/a?ref=1") == reader.read(f"{site}/a?ref=2")
    first, second = reader.read(f"{site}/view?id=1"), reader.read(f"{site}/view?id=2")
    assert isinstance(first, Article) and isinstance(second, Article)
    assert (first.markdown[:20], second.markdown[:20]) == ("The text of id=1. Th", "The text of id=2. Th")
    assert len(reader.all_stories()) == 3


def test_two_dead_articles_stay_two_stories(site, follow):
    reader = follow(("/dead-1", ""), ("/dead-2", ""))
    assert reader.read(f"{site}/dead-1") == reader.read(f"{site}/dead-2") == NoArticle("too_little_text")
    assert len(reader.all_stories()) == 2


def test_the_longest_feed_text_wins(site, follow):
    reader = follow(("/short", "<p>Read more</p>"))
    Handler.feeds["/lobsters.xml"] = Handler.feeds["/lobsters.xml"].replace(
        escape("<p>Read more</p>").encode(), escape(FEED_HTML).encode()
    )
    (reader.sites_path.parent.parent / "data" / "sites" / "lobsters.json").unlink()
    reader.refresh()
    assert isinstance(reader.read(f"{site}/short"), Article)


def test_a_cancel_leaves_no_draft(site, reader, tmp_path):
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        reader.read(f"{site}/enough", cancel)
    assert not (tmp_path / "data").exists()


class Terminal:
    def __init__(self, home: Path) -> None:
        self.home = home
        self.vault = home / "Documents" / "Second Brain"
        self.vault.mkdir(parents=True)
        self.config = home / ".config" / "smolreader" / "config.toml"
        self.config.parent.mkdir(parents=True)
        self.config.write_text('vault = "~/Documents/Second Brain"\nfolder = "Reading/Articles"\n')

    def save(self, url: str, *options: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        command = [Path(sys.executable).with_name("smolreader"), "save", url, *options]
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


def test_save_with_a_summary(site, terminal, ollama):
    use_ollama(terminal.config.parent, ollama.url)
    ollama.lines = answer("One file is enough.", ["sqlite", "queues"])
    result = terminal.save(f"{site}/enough", "--summary")
    [path] = terminal.files()
    assert (result.returncode, result.stdout, result.stderr) == (0, f"{path}\n", "")
    text = path.read_text()
    assert '\ntags: ["sqlite", "queues"]\n' in text
    assert "\n## Summary\n\n> Written by gemma4:e4b. One file is enough.\n\n## Article\n" in text
    assert "Known tags: none yet\n\nTitle: Why SQLite is enough\n" in ollama.requests[0]["messages"][1]["content"]

    ollama.lines = answer("Another summary.", ["other"])
    assert terminal.save(f"{site}/enough", "--summary").returncode == 0
    assert '\ntags: ["sqlite", "queues"]\n' in path.read_text() and "Another summary." in path.read_text()
    assert "Known tags: sqlite, queues\n" in ollama.requests[1]["messages"][1]["content"]


def test_save_with_no_ollama_saves_the_article_and_says_why(site, terminal):
    url = closed_port_url()
    use_ollama(terminal.config.parent, url)
    result = terminal.save(f"{site}/enough", "--summary")
    [path] = terminal.files()
    assert (result.returncode, result.stdout, result.stderr) == (1, f"{path}\n", f"No reply from {url}\n")
    assert "## Article" in path.read_text() and "## Summary" not in path.read_text()


def test_save_with_a_summary_and_no_model_asks_for_no_page(site, terminal):
    requests = len(Handler.seen)
    result = terminal.save(f"{site}/enough", "--summary")
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr == f"No model in {terminal.config}\n"
    assert len(Handler.seen) == requests and terminal.files() == []


def test_save_uses_your_template(site, terminal):
    template = terminal.config.parent / "templates" / "article.md.j2"
    template.parent.mkdir()
    template.write_text("mine: {{ title }}")
    terminal.save(f"{site}/enough")
    [path] = terminal.files()
    assert path.read_text() == "mine: Why SQLite is enough"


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
    assert error(f"{site}/enough") == f"No vault in {terminal.config}\n"
    assert terminal.files() == []
