"""The four lists that are not a site."""

from pathlib import Path

import pytest

from smolreader.api import Reader
from smolreader.lists import ALL, LATER, NOTES, SAVED, Place
from smolreader.model import Highlight
from smolreader.store.drafts import Link
from smolreader.urls import url_key
from tests.demo import NOW, STORIES, add_notes, article, write_home

URL = STORIES[0][1]
KEY = url_key(URL)


@pytest.fixture
def reader(tmp_path: Path) -> Reader:
    config, data = tmp_path / "config", tmp_path / "data"
    write_home(config, data)
    (tmp_path / "vault").mkdir()
    (config / "config.toml").write_text(f'vault = "{tmp_path / "vault"}"')
    return Reader(config, data, lambda: NOW)


def titles(reader: Reader, place: Place) -> list[str]:
    return [entry.title for entry in reader.listing(place).entries]


def test_a_row_has_the_tags_the_time_and_the_discussion_of_its_story(reader):
    [entry] = [entry for entry in reader.listing(ALL).entries if entry.url == URL]
    assert (entry.tags, entry.discussion_url, entry.opened) == ("HN L", "https://hn.example/item/1", False)
    lobsters = Place("site", "Lobsters", "lobsters")
    [entry] = [entry for entry in reader.listing(lobsters).entries if entry.url == URL]
    assert entry.discussion_url == "https://lobsters.example/item/1"


def test_later(reader):
    assert titles(reader, LATER) == [STORIES[4][0]]
    reader.events.mark("later", KEY, True, NOW)
    assert titles(reader, LATER) == [STORIES[0][0], STORIES[4][0]]


def test_an_article_is_in_notes_until_the_vault_has_every_note(reader, tmp_path):
    assert titles(reader, NOTES) == []
    add_notes(tmp_path / "data")
    assert titles(reader, NOTES) == [STORIES[0][0]]
    path = reader.save(KEY)
    assert titles(reader, NOTES) == []
    reader.drafts.save_highlights(KEY, [Highlight("b", 2, 0, 4, "This")])
    assert titles(reader, NOTES) == [STORIES[0][0]]
    reader.save(KEY)
    assert titles(reader, NOTES) == []
    path.unlink()
    assert titles(reader, NOTES) == [STORIES[0][0]]


def test_deleted_notes_do_not_keep_an_article_in_notes(reader):
    reader.drafts.save_note(KEY, "Hm.")
    reader.drafts.save_note(KEY, "")
    reader.drafts.save_highlights(KEY, [])
    assert titles(reader, NOTES) == []


def test_the_last_save_is_first(reader, tmp_path):
    old = article("https://old.example/post", "An article that left its site")
    reader.drafts.save_article(old, [Link("Bubbles", "https://bubbles.example/9")], [old.key])
    first = reader.save(KEY)
    reader.save(old.key)
    assert titles(reader, SAVED) == [old.title, STORIES[0][0]]
    entry = reader.listing(SAVED).entries[0]
    assert (entry.tags, entry.discussion_url, entry.when) == ("B", "https://bubbles.example/9", NOW.date())
    assert reader.saved_path(URL) == first
    assert reader.saved_path("https://other.example/") is None
    add_notes(tmp_path / "data")
    reader.save(KEY)
    assert titles(reader, SAVED) == [STORIES[0][0], old.title]


def test_an_article_with_two_addresses_is_one_row(reader):
    other = article("https://mirror.example/enough")
    reader.events.same_as(other.key, KEY, NOW)
    reader.save(KEY)
    [entry] = reader.listing(SAVED).entries
    assert entry.key == KEY
    assert reader.saved_path(other.url) == reader.saved_path(URL)


def test_the_time_and_the_error_of_a_site(reader):
    assert (reader.listing(ALL).updated, reader.listing(ALL).error) == (NOW, None)
    assert reader.listing(Place("site", "Bubbles", "bubbles")).error == "HTTP 503"
    assert reader.listing(SAVED).updated is None
