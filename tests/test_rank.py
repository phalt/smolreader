from datetime import UTC, datetime, timedelta

from smolreader.model import Sighting, UrlKey
from smolreader.rank import balanced, merge
from smolreader.store.events import Marks

NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)


def seen(name: str, site: str, rank: int, hours: float) -> Sighting:
    at = NOW - timedelta(hours=hours)
    return Sighting(site, UrlKey(name), f"https://{name}", name, rank, at, at)


def order(*sightings: Sighting) -> list[str]:
    return [story.key for story in balanced(merge(sightings, Marks()), NOW)]


def test_the_balanced_order_of_the_handoff():
    assert order(
        seen("old blog post", "blog a", 1, 6 * 24),
        seen("hn 30", "hn", 30, 8),
        seen("hn 1", "hn", 1, 5),
        seen("new blog post", "blog b", 1, 3),
        seen("on two sites", "hn", 10, 6),
        seen("on two sites", "lobsters", 10, 6),
    ) == ["on two sites", "new blog post", "hn 1", "hn 30", "old blog post"]


def test_stories_leave_after_14_days():
    assert order(seen("in", "a", 1, 14 * 24), seen("out", "a", 2, 14 * 24 + 1)) == ["in"]


def test_a_link_on_two_sites_is_one_story():
    (story,) = merge([seen("x", "hn", 1, 1), seen("x", "lobsters", 4, 2)], Marks())
    assert [s.site_id for s in story.sightings] == ["hn", "lobsters"]


def test_same_as_joins_two_addresses_and_hidden_removes_both():
    sightings = [seen("short", "hn", 1, 1), seen("long", "lobsters", 1, 1), seen("other", "hn", 2, 1)]
    same = {UrlKey("short"): UrlKey("long")}
    assert [(s.key, len(s.sightings)) for s in merge(sightings, Marks(same_as=same))] == [("long", 2), ("other", 1)]
    hidden = Marks(hidden=frozenset({UrlKey("long")}), same_as=same)
    assert [s.key for s in merge(sightings, hidden)] == ["other"]


def test_two_addresses_of_one_article_on_one_site_count_once():
    marks = Marks(same_as={UrlKey("short"): UrlKey("long")})
    (story,) = merge([seen("long", "hn", 1, 1), seen("short", "hn", 2, 1)], marks)
    assert [s.rank for s in story.sightings] == [1]


def test_the_score_halves_in_48_hours():
    assert order(seen("two days", "a", 1, 48), seen("rank 11", "a", 11, 0)) == ["rank 11", "two days"]
    assert order(seen("rank 13", "a", 13, 0), seen("two days", "a", 1, 47)) == ["two days", "rank 13"]


def test_the_newest_is_first_when_two_scores_are_equal():
    old = [seen("old", site, 14, 48) for site in ("a", "b")]
    assert order(*old, seen("new", "c", 14, 0)) == ["new", "old"]
