"""Runs a real HTTP server on this computer, so the tests see what a site sees."""

import gzip
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from smolreader.fetch import Fetched, Fetcher, FetchFailed, NotModified, Page

LAST_MODIFIED = "Fri, 11 Dec 2026 14:48:53 GMT"


class Handler(BaseHTTPRequestHandler):
    seen: list[dict[str, str]] = []

    def log_message(self, format: str, *args: object) -> None:
        pass

    def reply(self, status: int, headers: dict[str, str] | None = None, body: bytes = b"") -> None:
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self.seen.append(dict(self.headers))
        name, _, value = self.path.strip("/").partition("/")
        match name:
            case "page":
                headers = {
                    "Content-Type": "Text/HTML; charset=iso-8859-1",
                    "ETag": '"1"',
                    "Last-Modified": LAST_MODIFIED,
                }
                self.reply(200, headers, "café".encode("iso-8859-1"))
            case "same":
                self.reply(304 if self.headers.get("If-None-Match") == '"1"' else 200)
            case "status":
                self.reply(int(value))
            case "wait":
                self.reply(429, {"Retry-After": value})
            case "wait-date":
                self.reply(503, {"Retry-After": format_datetime(datetime.now(UTC) + timedelta(hours=1), usegmt=True)})
            case "hops":
                self.reply(302, {"Location": f"/hops/{int(value) - 1}"} if value != "0" else {"Location": "/page"})
            case "file":
                self.reply(302, {"Location": "file:///etc/passwd"})
            case "bad-host":
                self.reply(302, {"Location": "http://a..b/"})
            case "bomb":
                self.reply(200, {"Content-Encoding": "gzip"}, gzip.compress(b"0" * 3_000_000))
            case "drip":
                self.send_response(200)
                self.end_headers()
                for _ in range(40):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    time.sleep(0.05)


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def fetcher() -> Iterator[Fetcher]:
    with Fetcher() as fetcher:
        yield fetcher


def failure(fetched: Fetched) -> FetchFailed:
    assert isinstance(fetched, FetchFailed)
    return fetched


def test_gets_a_page(site, fetcher):
    assert fetcher.get(f"{site}/page") == Page(
        url=f"{site}/page",
        body="café".encode("iso-8859-1"),
        media_type="text/html",
        charset="iso-8859-1",
        etag='"1"',
        last_modified=LAST_MODIFIED,
    )


def test_sends_the_app_name_and_the_saved_values(site, fetcher):
    fetcher.get(f"{site}/page", etag='"1"', last_modified=LAST_MODIFIED)
    sent = Handler.seen[-1]
    assert sent["User-Agent"].startswith("smolreader/")
    assert (sent["If-None-Match"], sent["If-Modified-Since"]) == ('"1"', LAST_MODIFIED)


def test_not_modified(site, fetcher):
    assert fetcher.get(f"{site}/same", etag='"1"') == NotModified()


@pytest.mark.parametrize("status", [401, 403, 404, 500])
def test_an_error_status_is_blocked(site, fetcher, status):
    assert fetcher.get(f"{site}/status/{status}") == FetchFailed("blocked", f"HTTP {status}")


def test_retry_after_seconds_and_date(site, fetcher):
    assert failure(fetcher.get(f"{site}/wait/120")).retry_after == timedelta(seconds=120)
    wait = failure(fetcher.get(f"{site}/wait-date")).retry_after
    assert wait is not None and timedelta(minutes=59) < wait <= timedelta(hours=1)
    assert failure(fetcher.get(f"{site}/wait/soon")).retry_after is None


def test_follows_five_redirects_and_no_more(site, fetcher):
    page = fetcher.get(f"{site}/hops/4")
    assert isinstance(page, Page) and page.url == f"{site}/page"
    assert failure(fetcher.get(f"{site}/hops/5")).reason == "unreachable"


def test_does_not_leave_http(site, fetcher):
    assert failure(fetcher.get(f"{site}/file")).reason == "unreachable"
    assert failure(fetcher.get("file:///etc/passwd")).reason == "unreachable"


def test_stops_a_reply_that_grows_past_the_limit(site):
    with Fetcher(max_bytes=1_000_000) as fetcher:
        assert failure(fetcher.get(f"{site}/bomb")).reason == "too_big"
    with Fetcher(max_bytes=3_000_000) as fetcher:
        assert isinstance(fetcher.get(f"{site}/bomb"), Page)


def test_stops_a_slow_reply(site):
    started = time.monotonic()
    with Fetcher(timeout_s=0.3) as fetcher:
        assert failure(fetcher.get(f"{site}/drip")).reason == "unreachable"
    assert time.monotonic() - started < 1.5


def test_a_dead_host_is_unreachable(fetcher):
    assert failure(fetcher.get("http://127.0.0.1:1/")).reason == "unreachable"


@pytest.mark.parametrize("url", ["http://a..b/", "http://xn--/", "http://" + "a" * 64 + ".example/"])
def test_a_host_name_that_cannot_exist_is_unreachable(fetcher, url):
    assert failure(fetcher.get(url)).reason == "unreachable"


def test_a_redirect_to_a_host_name_that_cannot_exist_is_unreachable(site, fetcher):
    assert failure(fetcher.get(f"{site}/bad-host")).reason == "unreachable"
