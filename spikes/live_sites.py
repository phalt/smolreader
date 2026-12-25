# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "feedparser>=6.0.12",
#     "httpx>=0.28",
#     "pydefuddle @ git+https://github.com/phalt/pydefuddle@6a09325960a0e9fc438c999eb66eff13bb176d4f",
# ]
# ///
"""Answers handoff section 9 with live requests, and counts how many linked articles pydefuddle can read.

uv run spikes/live_sites.py            one request per site, then one per article
uv run spikes/live_sites.py --no-read  the sites only
"""

import argparse
import collections
import concurrent.futures
import re
import time
from urllib.parse import urlsplit

import feedparser
import httpx
from pydefuddle import defuddle

FEEDS = {
    "HN": "https://news.ycombinator.com/rss",
    "Lobsters": "https://lobste.rs/rss",
    "Bubbles": "https://bubbles.town/feed",
    "Blog": "https://paulwrites.software/feed.xml",
}
HEADERS = {"User-Agent": "smolreader/0.0 (feed reader)"}
LIMIT_BYTES = 5_000_000
MIN_WORDS = 50


def key(url: str) -> str:
    parts = urlsplit(url)
    return parts.netloc.removeprefix("www.") + parts.path.rstrip("/") + (f"?{parts.query}" if parts.query else "")


def read(client: httpx.Client, url: str) -> tuple[str, int, float]:
    """The outcome, the word count and the pydefuddle time in seconds."""
    try:
        response = client.get(url)
    except httpx.HTTPError as error:
        return f"unreachable ({type(error).__name__})", 0, 0
    if response.status_code != 200:
        return f"blocked ({response.status_code})", 0, 0
    if "html" not in response.headers.get("content-type", ""):
        return f"not_html ({response.headers.get('content-type', '?').split(';')[0]})", 0, 0
    if len(response.content) > LIMIT_BYTES:
        return "too_big", 0, 0
    started = time.perf_counter()
    result = defuddle(response.text, url=str(response.url))
    took = time.perf_counter() - started
    words = len(result.markdown.split())
    return ("ok" if words >= MIN_WORDS else "too_little_text"), words, took


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-read", action="store_true")
    args = parser.parse_args()
    client = httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20)

    links: dict[str, dict[str, str]] = {}
    for name, url in FEEDS.items():
        started = time.perf_counter()
        response = client.get(url)
        took = time.perf_counter() - started
        feed = feedparser.parse(response.content)
        entries = feed.entries
        links[name] = {key(entry.link): entry.link for entry in entries}
        full = sum(
            len(re.sub("<[^>]+>", " ", e.get("content", [{}])[0].get("value", "")).split()) > 200 for e in entries
        )
        print(
            f"{name}: HTTP {response.status_code}, {took:.2f} s, {len(entries)} items, "
            f"{sum('comments' in e for e in entries)} with a comments link, "
            f"{sum('published' in e for e in entries)} with a date, {full} with over 200 words of text, "
            f"etag={'etag' in response.headers}, last-modified={'last-modified' in response.headers}"
        )

    names = list(links)
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            print(f"shared by {first} and {second}: {len(links[first].keys() & links[second].keys())}")

    if args.no_read:
        return
    for name, urls in links.items():
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            results = list(zip(urls.values(), pool.map(lambda url: read(client, url), urls.values()), strict=True))
        print(f"\n{name}: {dict(collections.Counter(outcome.split(' (')[0] for _, (outcome, _, _) in results))}")
        times = sorted(took for _, (_, _, took) in results if took)
        print(f"  pydefuddle time, 8 at once: median {times[len(times) // 2]:.2f} s, slowest {times[-1]:.2f} s")
        for url, (outcome, words, _) in results:
            if outcome != "ok" or words < 150:
                print(f"  {outcome:30} {words:6} {url}")


main()
