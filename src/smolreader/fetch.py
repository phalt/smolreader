"""The only module that imports httpx. It gets one address and never raises for a bad site."""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import TYPE_CHECKING, Literal, Self

from smolreader import version
from smolreader.urls import is_web_url

if TYPE_CHECKING:
    import httpx

MAX_REDIRECTS = 5
MAX_BYTES = 5_000_000
TIMEOUT_S = 20.0


@dataclass(frozen=True)
class Page:
    """`url` is the address after redirects. `media_type` is lowercase, for example "text/html"."""

    url: str
    body: bytes
    media_type: str
    charset: str | None
    etag: str | None
    last_modified: str | None


@dataclass(frozen=True)
class NotModified:
    """The site says that the copy with this ETag or date is still good."""


@dataclass(frozen=True)
class FetchFailed:
    """`retry_after` is how long the site asks us to wait."""

    reason: Literal["unreachable", "blocked", "too_big"]
    detail: str
    retry_after: timedelta | None = None


Fetched = Page | NotModified | FetchFailed


class Fetcher:
    """Safe to use from many threads."""

    def __init__(self, timeout_s: float = TIMEOUT_S, max_bytes: int = MAX_BYTES) -> None:
        import httpx  # The app opens without it. Each adapter loads its library when you first need it (D26).

        self.timeout_s = timeout_s
        self.max_bytes = max_bytes
        self._client = httpx.Client(
            headers={"User-Agent": f"smolreader/{version()}"},
            follow_redirects=True,
            max_redirects=MAX_REDIRECTS,
            timeout=timeout_s,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._client.close()

    def get(self, url: str, etag: str | None = None, last_modified: str | None = None) -> Fetched:
        import httpx

        if not is_web_url(url):
            return FetchFailed("unreachable", "not an http or https address")
        headers = {}
        # A header can hold only ASCII. A site can send other text in these.
        if etag and etag.isascii():
            headers["If-None-Match"] = etag
        if last_modified and last_modified.isascii():
            headers["If-Modified-Since"] = last_modified
        deadline = time.monotonic() + self.timeout_s
        try:
            with self._client.stream("GET", url, headers=headers) as response:
                return self._read(response, deadline)
        # httpx raises UnicodeError for a host name that it cannot encode, such as `a..b`.
        except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as error:
            return FetchFailed("unreachable", str(error) or type(error).__name__)

    def _read(self, response: httpx.Response, deadline: float) -> Fetched:
        if response.status_code == 304:
            return NotModified()
        if response.status_code != 200:
            wait = _retry_after(response.headers.get("Retry-After"), datetime.now(UTC))
            return FetchFailed("blocked", f"HTTP {response.status_code}", wait)
        body = bytearray()
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > self.max_bytes:
                return FetchFailed("too_big", f"over {self.max_bytes // 1_000_000} MB")
            # httpx limits the wait for each chunk, not the whole reply. A slow site can send one byte at a time.
            if time.monotonic() > deadline:
                return FetchFailed("unreachable", f"no complete reply in {self.timeout_s:.0f} s")
        return Page(
            url=str(response.url),
            body=bytes(body),
            media_type=response.headers.get("Content-Type", "").split(";")[0].strip().lower(),
            charset=response.charset_encoding,
            etag=response.headers.get("ETag"),
            last_modified=response.headers.get("Last-Modified"),
        )


def _retry_after(value: str | None, now: datetime) -> timedelta | None:
    """The header is a number of seconds or an HTTP date."""
    if value is None:
        return None
    try:
        if value.strip().isdecimal():
            return timedelta(seconds=int(value))
        when = parsedate_to_datetime(value)
        return max(when.replace(tzinfo=when.tzinfo or UTC) - now, timedelta())
    except ValueError, OverflowError:
        return None
