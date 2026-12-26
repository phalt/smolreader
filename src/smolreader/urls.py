import re
from urllib.parse import SplitResult, parse_qsl, urlencode, urlsplit

from smolreader.model import UrlKey

_TRACKING = {
    "_hsenc", "_hsmi", "dclid", "fbclid", "gbraid", "gclid", "igshid", "mc_cid", "mc_eid", "mkt_tok", "msclkid",
    "twclid", "wbraid", "yclid",
}  # fmt: skip
_DEFAULT_PORTS = {"http": 80, "https": 443}
_YOUTUBE_VIDEO = re.compile(r"/(?:shorts|live|embed)/([\w-]+)")
_ARXIV_PAPER = re.compile(r"/(?:abs|pdf|html)/(.+?)(?:\.pdf)?")


def is_web_url(url: str) -> bool:
    """The app opens only these. Check each address where it enters the app."""
    try:
        parts = urlsplit(url)
        _ = parts.port  # A bad port raises ValueError here.
    except ValueError:
        return False
    return parts.scheme in _DEFAULT_PORTS and bool(parts.hostname)


def web_address(typed: str) -> str | None:
    """The address that a person means. `example.com/feed` has no scheme, so it gets https."""
    text = typed.strip()
    if " " in text or not text.isprintable():
        return None
    if "://" not in text:
        if "@" in text.partition("/")[0]:
            return None
        text = f"https://{text}"
    return text if is_web_url(text) else None


def url_key(url: str) -> UrlKey:
    """The same key for two addresses of one page. `url` must pass `is_web_url`."""
    parts = urlsplit(url)
    host = (parts.hostname or "").rstrip(".").removeprefix("www.")
    path = parts.path.rstrip("/")
    query = [(name, value) for name, value in parse_qsl(parts.query, keep_blank_values=True) if not _tracks(name)]

    if video := _youtube_video(host, path, dict(query)):
        return UrlKey(f"youtube.com/watch?v={video}")
    if host == "arxiv.org" and (paper := _ARXIV_PAPER.fullmatch(path)):
        path = f"/abs/{paper[1]}"

    # Sorts by name only: the order of two values with one name can change the page.
    query.sort(key=lambda pair: pair[0])
    return UrlKey(f"{host}{_port(parts)}{path}" + (f"?{urlencode(query)}" if query else ""))


def _tracks(name: str) -> bool:
    return name.lower().startswith("utm_") or name.lower() in _TRACKING


def _port(parts: SplitResult) -> str:
    return "" if parts.port in (None, _DEFAULT_PORTS.get(parts.scheme)) else f":{parts.port}"


def _youtube_video(host: str, path: str, query: dict[str, str]) -> str | None:
    if host == "youtu.be":
        return path.removeprefix("/") or None
    if host not in ("youtube.com", "m.youtube.com"):
        return None
    if path == "/watch":
        return query.get("v")
    match = _YOUTUBE_VIDEO.fullmatch(path)
    return match[1] if match else None
