"""The four lists that are not a site."""

from dataclasses import replace
from pathlib import Path

import pytest

from smolreader.api import Reader
from smolreader.lists import ALL, LATER, NOTES, SAVED, Entry, Place
from smolreader.model import Article, Assist, Highlight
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


def row(reader: Reader, place: Place, title: str) -> Entry:
    return next(entry for entry in reader.listing(place).entries if entry.title == title)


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
    assert titles(reader, NOTES) == [], "you can delete or move the file"


def test_a_summary_does_not_put_an_article_in_notes(reader):
    reader.drafts.save_assist(KEY, Assist("Short.", ("sqlite",), "gemma4:e4b"))
    assert titles(reader, NOTES) == []
    reader.drafts.save_note(KEY, "Hm.")
    reader.save(KEY)
    reader.drafts.save_assist(KEY, Assist("Shorter.", ("sqlite", "queues"), "gemma4:e4b"))
    assert titles(reader, NOTES) == []


def test_the_known_tags_are_in_saved_articles_and_the_most_used_is_first(reader):
    def tag(url: str, *tags: str, save: bool = True) -> None:
        found = article(url)
        reader.drafts.save_article(found, [], [found.key])
        reader.drafts.save_assist(found.key, Assist("", tags, ""))
        if save:
            reader.save(found.key)

    assert reader.known_tags() == ()
    tag("https://a.example/1", "old", "SQLite", "wrong")
    tag("https://a.example/2", "SQLite", "new", "newer")
    tag("https://a.example/3", "suggested", save=False)
    assert reader.known_tags() == ("SQLite", "new", "newer", "old", "wrong")
    tag("https://a.example/1", "old", "SQLite")
    assert reader.known_tags() == ("SQLite", "old", "new", "newer")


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
    assert [reader.saved_path(entry) for entry in reader.listing(SAVED).entries][1] == first
    assert reader.saved_path(row(reader, ALL, STORIES[0][0])) == first
    assert reader.saved_path(row(reader, ALL, STORIES[1][0])) is None
    add_notes(tmp_path / "data")
    reader.save(KEY)
    assert titles(reader, SAVED) == [STORIES[0][0], old.title]


def test_an_article_with_two_addresses_is_one_row(reader):
    other = article("https://mirror.example/enough")
    reader.events.same_as(other.key, KEY, NOW)
    first = reader.save(KEY)
    [entry] = reader.listing(SAVED).entries
    assert entry.key == KEY
    first.rename(first.with_name("Moved.md"))
    reader.drafts.save_article(replace(article("https://b.example/"), title=STORIES[0][0]), [], [])
    assert reader.save(url_key("https://b.example/")) == first
    assert reader.saved_path(entry) is None, "it is the file of another article now"


def test_the_time_and_the_error_of_a_site(reader):
    assert reader.listing(ALL).updated == NOW
    assert reader.listing(ALL).errors == {"bubbles": "HTTP 503"}
    assert reader.listing(SAVED).updated is None


def test_a_row_of_notes_opens_its_own_draft(reader):
    """The page redirected to an address that opens no draft."""
    moved = replace(article("https://a.example/post"), url="https://a.example/")
    reader.drafts.save_article(moved, [], [moved.key])
    reader.drafts.save_note(moved.key, "Hm.")
    found = reader.open(row(reader, NOTES, moved.title))
    assert isinstance(found, Article)
    assert found.key == moved.key


def test_an_article_leaves_later_after_its_address_changed(reader):
    a, b = url_key("https://a.example/1"), url_key("https://b.example/1")
    reader.events.mark("later", a, True, NOW)
    reader.events.same_as(a, b, NOW)
    assert b in reader.events.read().later
    reader.events.mark("later", b, False, NOW)
    assert b not in reader.events.read().later
    reader.events.mark("later", a, True, NOW)
    assert b in reader.events.read().later


@pytest.mark.parametrize("text", ["", "{", "[]", '{"links": [], "addresses": []}'])
def test_a_broken_article_is_not_in_the_lists(reader, tmp_path, text):
    add_notes(tmp_path / "data")
    reader.save(KEY)
    reader.drafts.save_note(KEY, "New.")
    [path] = tmp_path.glob("data/drafts/*/article.json")
    path.write_text(text)
    assert titles(reader, NOTES) == titles(reader, SAVED) == []


def test_a_broken_note_file_loses_only_the_broken_part(reader, tmp_path):
    add_notes(tmp_path / "data")
    [folder] = tmp_path.glob("data/drafts/*")
    (folder / "assist.json").write_text("{}")
    (folder / "note.md").write_bytes(b"caf\xe9")
    with (folder / "highlights.jsonl").open("a") as file:
        file.write('{"id": "x"}\n')
    with (tmp_path / "data/saves.jsonl").open("a") as file:
        file.write('{"state": "saved"}\n')
    draft = reader.drafts.load(KEY)
    assert draft is not None
    assert (draft.note, draft.assist, [h.id for h in draft.highlights]) == ("caf\ufffd", None, ["a"])
    assert titles(reader, NOTES) == [STORIES[0][0]]
