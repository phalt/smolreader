"""Gets an article again, with a real HTTP server on this computer."""

import threading
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from smolreader import pages
from smolreader.api import Cancelled, Reader
from smolreader.model import Article, Highlight, NoArticle
from smolreader.store.drafts import Draft
from tests.demo import SITES, STORIES, article, write_sites
from tests.e2e.sites import Web, serve

FIRST = "One file is enough for most small services. " * 5
SECOND = "Writes from many machines are the real limit. " * 5
THIRD = "Measure your own writes before you decide. " * 5
QUOTE, LOST = "Measure your own writes", "One file is enough"
OLD, NEW = [FIRST, SECOND, THIRD], ["An update, from today.", "A new start.", SECOND, THIRD]


@pytest.fixture
def web() -> Iterator[Web]:
    with serve() as web:
        web.articles["/0"] = "\n\n".join(OLD)
        yield web


@pytest.fixture
def reader(tmp_path: Path, web: Web) -> Reader:
    config = tmp_path / "config"
    write_sites(config, [replace(SITES[0], url=f"{web.url}/feed/hn")])
    (tmp_path / "vault").mkdir()
    (config / "config.toml").write_text(f'vault = "{tmp_path}/vault"\n')
    reader = Reader(config, tmp_path / "data")
    reader.refresh()
    return reader


def draft_of(reader: Reader, web: Web) -> Draft:
    found = reader.read(f"{web.url}/0")
    assert isinstance(found, Article)
    draft = reader.drafts.load(found.key)
    assert draft
    return draft


def again(reader: Reader, draft: Draft) -> Article:
    found = reader.get_again(draft.article, threading.Event())
    assert isinstance(found, Article)
    return found


def highlight(reader: Reader, draft: Draft) -> None:
    marks = [
        Highlight("a", 3, 0, len(QUOTE), QUOTE, "Do this."),
        Highlight("b", 1, 0, len(LOST), LOST, "Who says so?"),
    ]
    reader.drafts.save_highlights(draft.article.key, marks)


def test_the_page_as_it_is_now(reader: Reader, web: Web):
    draft = draft_of(reader, web)
    assert again(reader, draft) == draft.article
    web.articles["/0"] = "\n\n".join(NEW)
    new = again(reader, draft)
    assert (new.key, new.title, new.markdown.split("\n")[0]) == (draft.article.key, STORIES[0][0], NEW[0])
    assert draft_of(reader, web) == draft  # Nothing is stored.


def test_a_page_that_does_not_name_itself_keeps_its_title(reader: Reader, web: Web):
    web.pages["/0"] = f"<p>{FIRST}</p><p>{SECOND}</p>"
    draft = draft_of(reader, web)
    assert draft.article.title == STORIES[0][0]
    assert again(reader, draft).title == STORIES[0][0]


def test_a_page_with_no_article_gives_the_reason_and_not_the_feed_text(reader: Reader, web: Web):
    draft = draft_of(reader, web)
    feed_text = f"<description>{FIRST} {SECOND}</description></item>"
    web.pages["/feed/hn"] = web.feed("hn").replace("</item>", feed_text)
    late = Reader(reader.sites_path.parent, reader.sites_path.parents[1] / "again")
    late.refresh()
    web.articles["/0"] = "Members only."
    assert isinstance(late.read(f"{web.url}/0"), Article)  # From the feed.
    assert late.get_again(draft.article, threading.Event()) == NoArticle("too_little_text")
    web.broken.add("/0")
    assert late.get_again(draft.article, threading.Event()) == NoArticle("blocked")


def test_a_cancel(reader: Reader, web: Web):
    cancel = threading.Event()
    draft = draft_of(reader, web)
    cancel.set()
    with pytest.raises(Cancelled):
        reader.get_again(draft.article, cancel)


def replace_article(reader: Reader, draft: Draft) -> None:
    """The first of the two writes. A crash can come after it, and then the highlights have their old positions."""
    reader.drafts.save_article(again(reader, draft), draft.links, draft.addresses)


def list_of(saved: Path) -> str:
    return saved.read_text().partition("## Highlights\n")[2].partition("\n## Article")[0]


def test_a_save_puts_each_highlight_on_its_quote(reader: Reader, web: Web):
    draft = draft_of(reader, web)
    highlight(reader, draft)
    path = reader.save(draft.article.key)
    assert (
        list_of(path)
        == f"""
- {LOST} [[#^b-1|Go to text]]
	- Note: Who says so?
- {QUOTE} [[#^b-3|Go to text]]
	- Note: Do this.
"""
    )

    web.articles["/0"] = "\n\n".join(NEW)
    replace_article(reader, draft)
    assert reader.save(draft.article.key) == path
    assert (
        list_of(path)
        == f"""
- {QUOTE} [[#^b-4|Go to text]]
	- Note: Do this.
- {LOST}
	- Note: Who says so?
"""
    )
    assert path.read_text().endswith(f"{THIRD.strip()} ^b-4\n\n> [!note] {QUOTE}\n> Do this.\n")


def test_a_file_that_you_edited_keeps_its_article(reader: Reader, web: Web):
    draft = draft_of(reader, web)
    highlight(reader, draft)
    path = reader.save(draft.article.key)
    path.write_text(path.read_text() + "\nMine.\n")
    edited = path.read_text()
    web.articles["/0"] = "\n\n".join(NEW)
    replace_article(reader, draft)
    assert reader.save(draft.article.key) == path
    assert path.read_text() == edited


@pytest.mark.parametrize(
    ("words", "title", "why"),
    [
        (50, "Same", None),
        (500, "Same", None),
        (49, "Same", "49 words, was 100"),
        (49, "Just a moment...", "49 words, was 100"),
        (100, "Just a moment...", "Just a moment..."),
    ],
)
def test_a_text_that_can_be_another_page(words: int, title: str, why: str | None):
    old = replace(article(title="Same"), words=100)
    assert pages.doubt(old, replace(old, title=title, words=words, markdown="New.")) == why
