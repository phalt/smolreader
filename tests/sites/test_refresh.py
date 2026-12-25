from dataclasses import replace
from datetime import UTC, datetime, timedelta

from smolreader.fetch import FetchFailed, NotModified, Page
from smolreader.model import Site
from smolreader.sites.refresh import is_due, updated
from smolreader.store.events import Marks
from smolreader.store.snapshots import Snapshot, SnapshotStore
from smolreader.urls import url_key

SITE = Site("s", "Site", "S", "https://s.example/feed", 30)
NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)
DAY = timedelta(days=1)


def feed(*names: str, posted: datetime | None = NOW) -> Page:
    date = f"<pubDate>{posted:%a, %d %b %Y %H:%M:%S} +0000</pubDate>" if posted else ""
    items = "".join(f"<item><title>{n}</title><link>https://a.example/{n}</link>{date}</item>" for n in names)
    body = f'<rss version="2.0"><channel>{items}</channel></rss>'.encode()
    return Page(SITE.url, body, "application/rss+xml", None, '"tag"', None)


def titles(sightings) -> list[str]:
    return [s.title for s in sightings]


def test_a_story_that_leaves_the_site_stays_14_days():
    first = updated(Snapshot(), SITE, feed("a", "b"), NOW, Marks())
    second = updated(first, SITE, feed("c", "a"), NOW + DAY, Marks())
    assert (titles(second.live), titles(second.gone)) == (["c", "a"], ["b"])
    assert second.gone[0].rank == 2
    assert titles(updated(second, SITE, feed("c"), NOW + 14 * DAY, Marks()).gone) == ["b", "a"]
    assert titles(updated(second, SITE, feed("c"), NOW + 15 * DAY, Marks()).gone) == []


def test_a_story_in_later_never_expires():
    first = updated(Snapshot(), SITE, feed("a", "b"), NOW, Marks())
    later = Marks(later=frozenset({url_key("https://a.example/a")}))
    assert titles(updated(first, SITE, feed("c"), NOW + 400 * DAY, later).gone) == ["a"]


def test_a_later_mark_on_the_main_address_keeps_the_other_address():
    first = updated(Snapshot(), SITE, feed("a"), NOW, Marks())
    main = url_key("https://b.example/main")
    marks = Marks(later=frozenset({main}), same_as={url_key("https://a.example/a"): main})
    assert titles(updated(first, SITE, feed("c"), NOW + 400 * DAY, marks).gone) == ["a"]


def test_a_story_comes_back():
    snapshot = updated(Snapshot(), SITE, feed("a"), NOW, Marks())
    snapshot = updated(snapshot, SITE, feed("b"), NOW + DAY, Marks())
    snapshot = updated(snapshot, SITE, feed("a"), NOW + 2 * DAY, Marks())
    assert (titles(snapshot.live), titles(snapshot.gone)) == (["a"], ["b"])
    assert snapshot.live[0].first_seen == NOW


def test_an_old_post_that_is_still_in_the_feed_stays():
    snapshot = updated(Snapshot(), SITE, feed("a", posted=NOW - 400 * DAY), NOW, Marks())
    assert titles(snapshot.live) == ["a"]


def test_a_feed_with_no_dates_keeps_the_first_time_that_we_saw_the_story():
    first = updated(Snapshot(), SITE, feed("a", posted=None), NOW, Marks())
    second = updated(first, SITE, feed("a", posted=None), NOW + DAY, Marks())
    assert second.live[0].posted_at == NOW


def test_a_failure_keeps_the_last_good_list():
    good = updated(Snapshot(), SITE, feed("a"), NOW, Marks())
    not_a_feed = replace(feed(), body=b"<html>Please wait</html>")
    for bad in (FetchFailed("blocked", "HTTP 503"), not_a_feed):
        failed = updated(good, SITE, bad, NOW + DAY, Marks())
        assert failed.error in ("HTTP 503", "not a feed")
        assert (failed.live, failed.etag, failed.checked_at) == (good.live, good.etag, NOW + DAY)
        assert updated(failed, SITE, NotModified(), NOW + 2 * DAY, Marks()).error is None


def test_asks_a_site_once_in_10_minutes():
    assert is_due(Snapshot(), SITE, NOW)
    checked = updated(Snapshot(), SITE, feed("a"), NOW, Marks())
    assert not is_due(checked, SITE, NOW + timedelta(minutes=9, seconds=59))
    assert is_due(checked, SITE, NOW + timedelta(minutes=10))


def test_waits_as_long_as_the_site_asks_but_at_most_a_day():
    def after(wait: timedelta) -> Snapshot:
        return updated(Snapshot(), SITE, FetchFailed("blocked", "HTTP 429", wait), NOW, Marks())

    assert not is_due(after(timedelta(hours=1)), SITE, NOW + timedelta(minutes=59))
    assert is_due(after(timedelta(hours=1)), SITE, NOW + timedelta(hours=1))
    assert is_due(after(timedelta(days=900)), SITE, NOW + DAY)


def test_a_snapshot_reads_back_the_same(tmp_path):
    store = SnapshotStore(tmp_path)
    failed = FetchFailed("blocked", "HTTP 429", timedelta(hours=1))
    snapshot = updated(Snapshot(), SITE, feed("a", "日本"), NOW, Marks())
    snapshot = updated(updated(snapshot, SITE, feed("c"), NOW, Marks()), SITE, failed, NOW, Marks())
    store.write("s", snapshot)
    assert store.read("s") == snapshot


def test_a_missing_or_broken_snapshot_is_empty(tmp_path):
    store = SnapshotStore(tmp_path)
    assert store.read("s") == Snapshot()
    store.write("s", Snapshot(etag="x"))
    for content in (b"", b"{", b"[]", b"{}"):
        (tmp_path / "sites" / "s.json").write_bytes(content)
        assert store.read("s") == Snapshot()


def test_a_good_reply_ends_the_wait():
    waiting = updated(Snapshot(), SITE, FetchFailed("blocked", "HTTP 429", timedelta(hours=1)), NOW, Marks())
    assert updated(waiting, SITE, feed("a"), NOW + timedelta(hours=1), Marks()).wait_until is None


def test_new_settings_make_a_site_due_at_once():
    checked = updated(Snapshot(), SITE, feed("a"), NOW, Marks())
    assert is_due(checked, replace(SITE, limit=5), NOW)
    assert is_due(checked, replace(SITE, url="https://s.example/other"), NOW)
