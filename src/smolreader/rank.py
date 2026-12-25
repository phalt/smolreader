from collections.abc import Iterable
from datetime import datetime, timedelta

from smolreader.model import Sighting, Story, UrlKey
from smolreader.store.events import Marks

MAX_AGE = timedelta(days=14)
HALF_LIFE = timedelta(hours=48)


def merge(sightings: Iterable[Sighting], marks: Marks) -> list[Story]:
    """One story for each article, in the order of the first sighting. A site counts once in a story."""
    groups: dict[UrlKey, list[Sighting]] = {}
    for sighting in sightings:
        group = groups.setdefault(marks.main_key(sighting.key), [])
        if all(other.site_id != sighting.site_id for other in group):
            group.append(sighting)
    return [Story(key, tuple(group)) for key, group in groups.items() if key not in marks.hidden]


def posted_at(story: Story) -> datetime:
    return max(sighting.posted_at for sighting in story.sightings)


def balanced(stories: Iterable[Story], now: datetime) -> list[Story]:
    """The order of the All list. Site scores are not compared, because they do not measure the same thing."""
    recent = [story for story in stories if now - posted_at(story) <= MAX_AGE]
    return sorted(recent, key=lambda story: (_score(story, now), posted_at(story)), reverse=True)


def _score(story: Story, now: datetime) -> float:
    return sum(0.5 ** ((now - s.posted_at) / HALF_LIFE) / (10 + s.rank) for s in story.sightings)
