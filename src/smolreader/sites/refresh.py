from dataclasses import replace
from datetime import datetime, timedelta

from smolreader.fetch import Fetched, FetchFailed, NotModified
from smolreader.model import Sighting, Site
from smolreader.rank import MAX_AGE
from smolreader.sites.feed import FeedError, parse_feed
from smolreader.store.events import Marks
from smolreader.store.snapshots import Snapshot

MIN_INTERVAL = timedelta(minutes=10)
MAX_WAIT = timedelta(days=1)
"""The most that a `Retry-After` header can stop a site. A wrong header must not stop it for ever."""


def is_due(snapshot: Snapshot, now: datetime) -> bool:
    if snapshot.wait_until is not None and now < snapshot.wait_until:
        return False
    return snapshot.checked_at is None or now - snapshot.checked_at >= MIN_INTERVAL


def updated(old: Snapshot, site: Site, fetched: Fetched, now: datetime, marks: Marks) -> Snapshot:
    """The snapshot after one request. A failure keeps the last good list."""
    checked = replace(old, checked_at=now, wait_until=None, error=None)
    match fetched:
        case NotModified():
            return checked
        case FetchFailed(detail=detail, retry_after=wait):
            return replace(checked, error=detail, wait_until=now + min(wait, MAX_WAIT) if wait else None)
        case page:
            try:
                found = parse_feed(page, site, now)
            except FeedError as error:
                return replace(checked, error=str(error))
    before = {sighting.key: sighting for sighting in (*old.gone, *old.live)}
    live = tuple(_keep_first_times(sighting, before.get(sighting.key), now) for sighting in found)
    for sighting in live:
        before.pop(sighting.key, None)
    gone = tuple(s for s in before.values() if now - s.posted_at <= MAX_AGE or marks.main_key(s.key) in marks.later)
    return replace(checked, live=live, gone=gone, etag=page.etag, last_modified=page.last_modified)


def _keep_first_times(new: Sighting, old: Sighting | None, now: datetime) -> Sighting:
    if old is None:
        return new
    # `parse_feed` uses `now` when the feed gives no date.
    return replace(new, first_seen=old.first_seen, posted_at=old.posted_at if new.posted_at == now else new.posted_at)
