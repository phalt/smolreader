import json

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
    reply = {"model": "gemma4:e4b", "summary": "Short.", "tags": ["japan"]}
    (tmp_path / "drafts" / draft_id(KEY) / "assist.json").write_text(json.dumps(reply))
    assert drafts.load(KEY) == Draft(
        ARTICLE, LINKS, tuple(highlights), "my\r\nnote\n", Assist("Short.", ("japan",), "gemma4:e4b"), (KEY,)
    )


def test_a_new_copy_of_the_article_keeps_your_notes(tmp_path):
    drafts = Drafts(tmp_path)
    drafts.save_article(ARTICLE, (), [KEY])
    drafts.save_note(KEY, "note")
    drafts.save_article(ARTICLE, LINKS, [KEY])
    assert drafts.load(KEY) == Draft(ARTICLE, LINKS, note="note", addresses=(KEY,))
