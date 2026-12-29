"""Made-up sites, stories and one article with every kind of block. The app tests and the screenshots use them."""

import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from smolreader.adding import Found, NotFound
from smolreader.api import Reader
from smolreader.fetch import Page
from smolreader.model import Article, Assist, Extraction, Highlight, NoArticle, Sighting, Site, Step
from smolreader.store.drafts import Drafts, Link
from smolreader.store.events import EventLog
from smolreader.store.snapshots import Snapshot, SnapshotStore
from smolreader.urls import url_key

NOW = datetime(2026, 12, 25, 14, 5, tzinfo=UTC)

SITES = [
    Site("hn", "Hacker News", "HN", "https://news.example/rss", 30),
    Site("lobsters", "Lobsters", "L", "https://lobsters.example/rss", 30),
    Site("bubbles", "Bubbles", "B", "https://bubbles.example/feed", 30),
    Site("paul-writes", "Paul Writes", "PW", "https://writes.example/feed.xml", 30),
]

STORIES = [
    ("Why SQLite is enough for most things", "https://sqlite.example/enough", ["hn", "lobsters"], 6),
    ("A year of film photography", "https://photos.example/year", ["bubbles"], 9),
    ("Writing a terminal emulator", "https://term.example/emulator", ["hn", "lobsters", "bubbles"], 11),
    ("What did you build this year?", "https://news.example/item?id=4", ["hn"], 4),
    ("The joy of a plain text diary", "https://diary.example/joy", ["bubbles"], 26),
    ("Reading a 1986 disk with a Raspberry Pi", "https://disks.example/1986", ["lobsters"], 7),
    ("Show HN: [red]A list[/red] of the tools I use to keep 400 servers alive", "https://t.example/400", ["hn"], 5),
    ("Local models are good enough for triage", "https://models.example/triage", ["lobsters"], 8),
    ("The case for boring syntax", "https://syntax.example/boring", ["lobsters"], 8),
    ("A tiny RSS reader in 200 lines", "https://rss.example/tiny", ["hn", "bubbles"], 10),
    ("Fixing a 40 year old synth", "https://synth.example/fix", ["bubbles"], 30),
    ("Notes on a small reader", "https://writes.example/reader", ["paul-writes"], 960),
]

ARTICLE = """\
I have shipped the same boring database for nine years. Writes from many machines are the real limit. Reads never were.

This post is the long answer. It starts with a **power cut** and ends with a *very dull* [backup script](/backup).

## What broke first

The first product had `forty` customers and one server. ![A server on a shelf](/server.png)

- One writer, many readers
- Backups that you test
	- every month
	- on a clean machine, because a backup that you never restored is only a guess about what will happen later
- No cluster

1. Copy the file
2. Count the rows

> A lock is a queue that nobody designed.
>
> You learn its length on the worst day of the year.

| Product | Writes a day | Size | What it does |
| --- | --- | --- | --- |
| Shop | 40,000 | 2 GB | Orders, stock and the emails that go to each customer after an order |
| Notes | 900 | 80 MB | Sync |

```python
def copy(source: Path, target: Path) -> None:
    with sqlite3.connect(source) as db:
        db.execute("VACUUM INTO ?", (str(target),))  # Safe while the app writes, and it leaves no journal file
```

---

Most small services never need more than this. Measure your own writes for a week before you decide.
"""
QUOTE = "Writes from many machines are the real limit."
SUMMARY = (
    "Most small services never outgrow one SQLite file. The author runs three products on it and lists where it broke."
)


def sightings(site: Site) -> tuple[Sighting, ...]:
    mine = [(title, url, hours) for title, url, sites, hours in STORIES if site.id in sites]
    return tuple(
        Sighting(
            site_id=site.id,
            key=url_key(url),
            url=url,
            title=title,
            rank=rank,
            posted_at=NOW - timedelta(hours=hours),
            first_seen=NOW - timedelta(hours=hours),
            discussion_url=None if site.id == "paul-writes" else f"https://{site.id}.example/item/{rank}",
        )
        for rank, (title, url, hours) in enumerate(mine, 1)
    )


def article(url: str = STORIES[0][1], title: str = STORIES[0][0], markdown: str = ARTICLE) -> Article:
    return Article(url_key(url), url, title, "Jo Bloggs", "2026-12-23", markdown, words=len(markdown.split()))


def write_sites(config: Path, sites: list[Site] = SITES) -> None:
    config.mkdir(parents=True, exist_ok=True)
    lines = [
        f'[[site]]\nid = "{s.id}"\nname = "{s.name}"\ntag = "{s.tag}"\nurl = "{s.url}"\nlimit = {s.limit}\n'
        for s in sites
    ]
    (config / "sites.toml").write_text("\n".join(lines))


def write_home(config: Path, data: Path) -> None:
    """The sites were read a moment ago, so the app asks for nothing. One article has notes, a summary and tags."""
    write_sites(config)
    snapshots = SnapshotStore(data)
    for site in SITES:
        error = "HTTP 503" if site.id == "bubbles" else None
        snapshots.write(site.id, Snapshot(site.url, site.limit, sightings(site), checked_at=NOW, error=error))
    events = EventLog(data)
    for number in (3, 9):
        events.mark("opened", url_key(STORIES[number][1]), True, NOW)
    events.mark("later", url_key(STORIES[4][1]), True, NOW)
    drafts = Drafts(data)
    links = [Link("Hacker News", "https://hn.example/item/1"), Link("Lobsters", "https://lobsters.example/item/1")]
    drafts.save_article(article(), links, [url_key(STORIES[0][1])])


def add_notes(data: Path) -> None:
    drafts, key = Drafts(data), url_key(STORIES[0][1])
    start = ARTICLE.index(QUOTE)
    drafts.save_note(key, "Same limit as our session files.")
    drafts.save_highlights(
        key, [Highlight("a", 1, start, start + len(QUOTE), QUOTE, "Steal this for the queue design.")]
    )
    drafts.save_assist(key, Assist(SUMMARY, ("sqlite", "databases"), "gemma4:e4b"))


def _feed(name: str, tag: str, url: str, titles: list[str], *others: str) -> Found:
    items = "".join(f"<item><title>{title}</title><link>{url}/{at}</link></item>" for at, title in enumerate(titles))
    body = f'<rss version="2.0"><channel><title>{name}</title>{items}</channel></rss>'.encode()
    page = Page(url, body, "application/rss+xml", None, None, None)
    return Found(Site(name.lower().replace(" ", "-"), name, tag, url, 30), tuple(titles), page, NOW, others)


NEW_SITES = {
    "quiet.example": _feed(
        "The Quiet Garden",
        "TQG",
        "https://quiet.example/feed.xml",
        [
            "What the frost left",
            "Planting garlic on the shortest day of the year",
            "A shed is a small library",
            "Notes from a wet November, with a map of every slug that I met and what I said to each of them",
            "[red]Tomatoes[/red], again",
        ],
        "https://quiet.example/notes/feed.xml",
    ),
    "https://quiet.example/notes/feed.xml": _feed("Notes", "N", "https://quiet.example/notes/feed.xml", []),
    "plain.example": NotFound("No feed found"),
}


STEPS_OF_STUCK_ARTICLES: dict[str, tuple[Step, ...]] = {
    STORIES[2][1]: ("getting",),
    STORIES[9][1]: ("getting", "reading"),
}


class DemoReader(Reader):
    gate = threading.Event()
    page: Article | None = None
    """What `R` gets. None never comes."""

    def read(
        self, url: str, cancel: threading.Event | None = None, step: Callable[[Step], None] = lambda step: None
    ) -> Extraction:
        if url not in STEPS_OF_STUCK_ARTICLES:
            return super().read(url, cancel, step)
        for each in STEPS_OF_STUCK_ARTICLES[url]:
            step(each)
        self.gate.wait(5)
        return NoArticle("unreachable")

    def get_again(self, article: Article, cancel: threading.Event) -> Extraction:
        if self.page is None:
            self.gate.wait(5)
        return self.page or NoArticle("unreachable")

    def discover(self, address: str) -> Found | NotFound:
        if address not in NEW_SITES:
            self.gate.wait(5)
        return NEW_SITES.get(address, NotFound("HTTP 503"))
