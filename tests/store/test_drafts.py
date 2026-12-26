import json

import pytest

from smolreader.model import Article, Assist, Highlight, UrlKey
from smolreader.store.drafts import Draft, Drafts, Link, draft_id

KEY = UrlKey("example.com/日本")
ARTICLE = Article(KEY, "https://example.com/日本", "日本", None, "2026-12-23", "one\n\ntwo", 2)
LINKS = (Link("Lobsters", "https://lobste.rs/s/abc"),)


def test_an_article_that_you_did_not_open_has_no_draft(tmp_path):
    assert Drafts(tmp_path).load(KEY) is None


def test_a_new_draft_has_the_article_and_its_links(tmp_path):
    Drafts(tmp_path).save_article(ARTICLE, LINKS, [KEY])
    assert Drafts(tmp_path).load(KEY) == Draft(ARTICLE, LINKS, addresses=(KEY,))


def test_a_draft_has_your_notes_and_the_reply_of_the_model(tmp_path):
    highlights = [Highlight("a", 1, 0, 3, "one", "line\nline"), Highlight("b", 2, 0, 3, "two")]
    drafts = Drafts(tmp_path)
    drafts.save_article(ARTICLE, LINKS, [KEY])
    drafts.save_highlights(KEY, highlights)
    drafts.save_note(KEY, "my\r\nnote\n")
    assist = Assist("短い。", ("japan",), "gemma4:e4b")
    drafts.save_assist(KEY, assist)
    assert drafts.load(KEY) == Draft(ARTICLE, LINKS, tuple(highlights), "my\r\nnote\n", assist, (KEY,))


def test_a_new_copy_of_the_article_keeps_your_notes(tmp_path):
    drafts = Drafts(tmp_path)
    drafts.save_article(ARTICLE, (), [KEY])
    drafts.save_note(KEY, "note")
    drafts.save_article(ARTICLE, LINKS, [KEY])
    assert drafts.load(KEY) == Draft(ARTICLE, LINKS, note="note", addresses=(KEY,))


@pytest.mark.parametrize(
    "broken",
    [
        '{"id": "b", "block": 1, "start": 0, "end": 3, "quote": "one", "note": "a "quote" of mine"}',
        '{"id": "b", "block": 1, "start": 0, "end": null, "quote": "one", "note": null}',
        '{"id": "b", "block": 1, "start": 0.5, "end": 3, "quote": "one", "note": null}',
        '{"id": "b", "block": 1, "start": 3, "end": 3, "quote": "", "note": null}',
        '{"id": "b", "block": 1, "start": 0, "end": 3, "quote": "one", "note": 5}',
        "[1]",
    ],
)
def test_a_highlight_that_you_broke_does_not_show_and_stays_in_the_file(tmp_path, broken):
    drafts, good = Drafts(tmp_path), Highlight("a", 1, 0, 3, "one")
    drafts.save_article(ARTICLE, LINKS, [KEY])
    path = tmp_path / "drafts" / draft_id(KEY) / "highlights.jsonl"
    path.write_text(broken)
    for _ in range(2):
        drafts.save_highlights(KEY, [good])
        draft = drafts.load(KEY)
        assert draft and draft.highlights == (good,)
    assert path.read_text().splitlines()[1:] == [broken]


@pytest.mark.parametrize("broken", [{"summary": 3}, {"tags": "japan"}, {"tags": ["japan", 3]}, {"model": None}])
def test_a_reply_that_you_broke_is_no_reply(tmp_path, broken):
    drafts = Drafts(tmp_path)
    drafts.save_article(ARTICLE, LINKS, [KEY])
    reply = {"summary": "Short.", "tags": ["japan"], "model": "gemma4:e4b"}
    path = tmp_path / "drafts" / draft_id(KEY) / "assist.json"
    for text, expected in [(reply, Assist("Short.", ("japan",), "gemma4:e4b")), (reply | broken, None)]:
        path.write_text(json.dumps(text))
        draft = drafts.load(KEY)
        assert draft and draft.assist == expected
