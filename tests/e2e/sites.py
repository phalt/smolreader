"""A web server on this computer with the feeds and the pages of tests/demo.py. The real app reads it."""

import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from markdown_it import MarkdownIt

from tests.demo import ARTICLE, SITES, STORIES, write_sites


class Web(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.articles = {f"/{number}": ARTICLE for number in range(len(STORIES))}
        self.broken: set[str] = set()
        """The IDs of the sites that give an error."""
        self.slow: set[str] = set()
        """The paths that never reply. They close the connection after 30 seconds."""
        self.pages: dict[str, str] = {}
        self.asked: list[str] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    def page(self, path: str) -> str:
        title = escape(STORIES[int(path[1:])][0])
        body = MarkdownIt("gfm-like", {"linkify": False}).render(self.articles[path])
        return f"<html><head><title>{title}</title></head><body><article><h1>{title}</h1>{body}</article></body></html>"

    def feed(self, site_id: str) -> str:
        now = datetime.now(UTC)
        items = ""
        for number, (title, _, sites, hours) in enumerate(STORIES):
            if site_id in sites:
                items += (
                    f"<item><title>{escape(title)}</title><link>{self.url}/{number}</link>"
                    f"<pubDate>{now - timedelta(hours=hours):%a, %d %b %Y %H:%M:%S} +0000</pubDate>"
                    f"<comments>{self.url}/talk/{site_id}/{number}</comments></item>"
                )
        return f'<rss version="2.0"><channel><title>{site_id}</title>{items}</channel></rss>'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        web = self.server
        assert isinstance(web, Web)
        web.asked.append(self.path)
        if self.path in web.slow:
            time.sleep(30)
            return  # The app is gone.
        site_id = self.path.removeprefix("/feed/")
        if site_id in web.broken:
            self.send_error(503)
            return
        text = web.pages.get(self.path)
        is_feed = text.startswith("<rss") if text is not None else self.path.startswith("/feed/")
        body = (text if text is not None else web.feed(site_id) if is_feed else web.page(self.path)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/rss+xml" if is_feed else "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def home_page(*feeds: str) -> str:
    links = "".join(f'<link rel="alternate" type="application/rss+xml" href="{feed}">' for feed in feeds)
    return f"<html><head><title>Home</title>{links}</head><body><p>Hello</p></body></html>"


def rss(title: str, *stories: str) -> str:
    items = "".join(f"<item><title>{story}</title><link>/{story}</link></item>" for story in stories)
    return f'<rss version="2.0"><channel><title>{title}</title>{items}</channel></rss>'


@contextmanager
def serve() -> Generator[Web]:
    with Web() as web:
        threading.Thread(target=web.serve_forever, daemon=True).start()
        yield web
        web.shutdown()


def make_home(home: Path, web: Web) -> None:
    """A home folder with the sites and a vault. The browser and the editor write what they open in a file. Smol
    does not move, so the tests know when the screen is ready.
    """
    config = home / ".config/smolreader"
    write_sites(config, [replace(site, url=f"{web.url}/feed/{site.id}") for site in SITES])
    vault = home / "Documents/Obsidian Vaults/My Vault"
    vault.mkdir(parents=True)
    (config / "config.toml").write_text(
        f'vault = "{vault}"\nfolder = "Reading/Articles from the web"\n[mascot]\nanimate = false\n'
    )
    for name in ("browser", "editor"):
        script = home / name
        script.write_text(f'#!/bin/sh\necho "$1" >> "{home}/{name}.txt"\n')
        script.chmod(0o755)


def environment(home: Path) -> dict[str, str]:
    return {"BROWSER": f"{home}/browser %s", "EDITOR": f"{home}/editor", "NO_PROXY": "127.0.0.1"}
