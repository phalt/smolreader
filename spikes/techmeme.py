# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "feedparser>=6.0.12",
#     "httpx>=0.28",
#     "pydefuddle @ git+https://github.com/phalt/pydefuddle@6a09325960a0e9fc438c999eb66eff13bb176d4f",
# ]
# ///
"""Finds the article behind each Techmeme feed item, and shows which ones pydefuddle can read.

uv run spikes/techmeme.py
"""

import concurrent.futures
import html
import re

import feedparser
import httpx
from pydefuddle import defuddle

# feedparser changes the tag case, so the pattern ignores case.
HEADLINE = re.compile(r'font-size: *1\.3em;?"><b><a href="([^"]+)"', re.IGNORECASE)


def read(client: httpx.Client, url: str) -> str:
    try:
        response = client.get(url)
    except httpx.HTTPError as error:
        return type(error).__name__
    if response.status_code != 200:
        return f"HTTP {response.status_code}"
    return f"{len(defuddle(response.text, url=str(response.url)).markdown.split())} words"


client = httpx.Client(headers={"User-Agent": "smolreader/0.0 (feed reader)"}, follow_redirects=True, timeout=20)
entries = feedparser.parse(client.get("https://www.techmeme.com/feed.xml").content, sanitize_html=False).entries
found = [HEADLINE.search(entry.description) for entry in entries]
urls = [html.unescape(match[1]) for match in found if match]
print(f"{len(entries)} items, {len(urls)} with an article link")
with concurrent.futures.ThreadPoolExecutor(6) as pool:
    for url, outcome in zip(urls, pool.map(lambda url: read(client, url), urls), strict=True):
        print(f"{outcome:14} {url}")
