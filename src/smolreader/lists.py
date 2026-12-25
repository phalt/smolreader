"""The rows of the sidebar and of each list."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from smolreader.model import Site, Story, UrlKey
from smolreader.rank import MAX_AGE, posted_at
from smolreader.store.drafts import Draft
from smolreader.store.events import Marks
from smolreader.store.saves import Contents, SaveRecord
from smolreader.store.snapshots import Snapshot


@dataclass(frozen=True)
class Place:
    """One row of the sidebar. `site_id` is only for kind "site"."""

    kind: Literal["all", "later", "notes", "saved", "site"]
    name: str
    site_id: str = ""


ALL, LATER, NOTES, SAVED = (
    Place("all", "All"),
    Place("later", "Later"),
    Place("notes", "Notes"),
    Place("saved", "Saved"),
)


@dataclass(frozen=True)
class Entry:
    """One row of a list. `when` is the time of the post, or the day of the save. It is None when the article left its
    sites. `draft` is the key of the draft that the row is about.
    """

    key: UrlKey
    url: str
    title: str
    tags: str
    when: datetime | date | None
    discussion_url: str | None
    opened: bool
    draft: UrlKey | None = None


@dataclass(frozen=True)
class Listing:
    """`updated` is the time of the last request to the sites in this list. `errors` is why the last request to a site
    failed, by site ID, for all sites.
    """

    entries: tuple[Entry, ...] = ()
    updated: datetime | None = None
    errors: Mapping[str, str] = field(default_factory=dict)


def tags(story: Story, sites: Iterable[Site]) -> str:
    return " ".join(site.tag for site in sites if any(s.site_id == site.id for s in story.sightings))


def from_story(story: Story, marks: Marks, sites: Sequence[Site], site_id: str = "") -> Entry:
    """The discussion is on the site that you look at, or on the first site that has one."""
    discussions = {s.site_id: s.discussion_url for s in story.sightings if s.discussion_url}
    return Entry(
        key=story.key,
        url=story.sightings[0].url,
        title=story.sightings[0].title,
        tags=tags(story, sites),
        when=posted_at(story),
        discussion_url=discussions.get(site_id) or next(iter(discussions.values()), None),
        opened=story.key in marks.opened,
    )


def from_draft(
    draft: Draft, stories: Mapping[UrlKey, Story], marks: Marks, sites: Sequence[Site], saved: date | None = None
) -> Entry:
    """The article can stay after its story left the sites."""
    article = draft.article
    key = marks.main_key(article.key)
    story = stories.get(key)
    names = {link.name for link in draft.links}
    return Entry(
        key=key,
        url=article.url,
        title=article.title,
        tags=tags(story, sites) if story else " ".join(site.tag for site in sites if site.name in names),
        when=saved or (posted_at(story) if story else None),
        discussion_url=draft.links[0].url if draft.links else None,
        opened=key in marks.opened,
        draft=article.key,
    )


def last_saves(records: Iterable[SaveRecord]) -> list[SaveRecord]:
    """The last finished save of each article, the newest first."""
    last: dict[UrlKey, SaveRecord] = {}
    for record in records:
        if record.state == "saved":
            last.pop(record.key, None)
            last[record.key] = record
    return list(reversed(last.values()))


def has_unsaved_notes(draft: Draft, last_save: SaveRecord | None) -> bool:
    """Whether the draft has a highlight or a note that no save wrote. When you delete the file, that is your choice, so
    the article does not come back.
    """
    notes = Contents.of(draft)
    missing = last_save.contents.new_in(notes) if last_save else notes
    return bool(missing.note or missing.highlights)


def of_site(snapshot: Snapshot, stories: Mapping[UrlKey, Story], marks: Marks, now: datetime) -> list[Story]:
    """The order of the site, then the stories of the last 14 days that left it, newest first."""
    recent = [sighting for sighting in snapshot.gone if now - sighting.posted_at <= MAX_AGE]
    gone = sorted(recent, key=lambda sighting: sighting.posted_at, reverse=True)
    keys = dict.fromkeys(marks.main_key(sighting.key) for sighting in (*snapshot.live, *gone))
    return [stories[key] for key in keys if key in stories]
