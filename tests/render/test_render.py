from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from smolreader.config.file import ConfigError
from smolreader.model import Article, Assist, Highlight, UrlKey
from smolreader.render.render import render_note, render_section
from smolreader.store.drafts import Draft, Link

SAVED = date(2026, 12, 24)
NO_TEMPLATES = Path("/no-templates")
FIXTURES = Path(__file__).parents[1] / "fixtures"
MARKDOWN = """\
I have shipped the same **boring** database for nine years. Writes from many machines are the real limit.

## What it does

- One file that you can copy.
- No server.

> The best tool is the one you know.
>
> Know it well.

| Size | Reads |
| --- | --- |
| 1 GB | fast |

```python
db.execute("PRAGMA x")

db.close()
```

The end. [^1]

[^1]: https://note.example"""


def article(markdown: str = MARKDOWN, **changes: str) -> Article:
    fields = {
        "url": "https://sqlite.example.org/enough",
        "title": "Why SQLite is enough",
        "author": "Jo Bloggs",
        "published": "2026-12-23",
    }
    return Article(key=UrlKey("sqlite.example.org/enough"), markdown=markdown, words=60, **(fields | changes))


def highlight(id: str, block: int, quote: str, note: str | None = None, start: int = 0) -> Highlight:
    return Highlight(id, block, start, start + len(quote), quote, note)


def body(markdown: str, *highlights: Highlight) -> str:
    note = render_note(Draft(article(markdown), highlights=highlights), SAVED, NO_TEMPLATES)
    return note.partition("## Article\n\n")[2]


def test_the_whole_file():
    draft = Draft(
        article(title='The "real" limit: writes'),
        links=(
            Link("Hacker News", "https://news.ycombinator.com/item?id=1"),
            Link("Lobsters", "https://lobste.rs/s/abc"),
        ),
        highlights=(
            highlight("f", 6, 'db.execute("PRAGMA x")', "Try this."),
            highlight("e", 5, "fast", "How fast?"),
            highlight("d", 4, "The best tool is the one you know.", "True."),
            highlight("c", 3, "No server.", "Two lines\nof note.\n\nAnd more."),
            highlight("b", 1, "Writes from many machines are the real limit.", "Steal this.", start=62),
            highlight("a", 1, "boring", start=28),
        ),
        note="Same limit as our session files.\n",
        assist=Assist(
            "Most small services never outgrow one file.\nSo keep it.", ("sqlite", "databases"), "gemma4:e4b"
        ),
    )
    assert render_note(draft, SAVED, NO_TEMPLATES) == (FIXTURES / "note.md").read_text(encoding="utf-8")


def test_a_file_with_no_notes():
    draft = Draft(Article(UrlKey("k"), "https://a.example", "Title", None, None, "Text.", 60))
    assert render_note(draft, SAVED, NO_TEMPLATES) == (
        '---\ntitle: "Title"\nurl: "https://a.example"\nsaved: 2026-12-24\nsource: smolreader\n---\n\n'
        "## Article\n\nText.\n"
    )


def test_a_date_that_is_not_iso_is_text_in_the_front_matter():
    note = render_note(Draft(article(published="May: 2026")), SAVED, NO_TEMPLATES)
    assert '\npublished: "May: 2026"\n' in note


def test_an_article_with_no_highlights_does_not_change():
    assert body(MARKDOWN) == MARKDOWN + "\n"


def test_the_text_around_a_highlight_does_not_change():
    changed = body(MARKDOWN, highlight("a", 2, "What it does"))
    assert changed == MARKDOWN.replace("## What it does", "## ==What it does== ^b-2") + "\n"


def test_a_note_does_not_join_the_next_block():
    text = body("# Head\nText.", highlight("a", 1, "Head", "Hm."))
    assert text == "# ==Head== ^b-1\n\n> [!note] Head\n> Hm.\n\nText.\n"


@pytest.mark.parametrize(
    ("source", "quote", "marked"),
    [
        ("One two three.", "two", "One ==two== three."),
        ("Read [the list](https://a.example) now.", "the list", "Read [==the list==](https://a.example) now."),
        ("One **two** three.", "two", "One **==two==** three."),
        ("Prices: $5 and $6.", "$5 and", "Prices: ==$5 and== $6."),
        ("One two two.", "two", None),
        ("One **two** three.", "One two three.", None),
        ("Run `make check` now.", "make", None),
        ("Run `make check` now.", "Run", "==Run== `make check` now."),
        (r"A foo\_bar in [a file](https://a.example/foo_bar).", "foo_bar", None),
        ("![a cat](https://a.example/c.png)", "a cat", None),
        ("un**believ**able", "believ", None),
        ("if a == b then", "then", None),
        ("$$\nx = y\n$$", "x = y", None),
        ("One  \ntwo", "One  \ntwo", None),
        ("One two.", "not here", None),
        ("One two.", " ", None),
    ],
)
def test_marks_only_text_that_is_there_once(source, quote, marked):
    assert body(source, highlight("a", 1, quote)) == f"{marked or source} ^b-1\n"


def test_two_highlights_in_one_block():
    text = body("One two three four.", highlight("b", 1, "three", start=8), highlight("a", 1, "One", start=0))
    assert text == "==One== two ==three== four. ^b-1\n"


def test_highlights_that_overlap_or_touch_get_one_mark():
    first, second = highlight("a", 1, "One two", start=0), highlight("b", 1, "two three", start=4)
    assert body("One two three.", first, second) == "==One two== three. ^b-1\n"
    touches = highlight("a", 1, "blue", start=0), highlight("b", 1, "berry", start=4)
    assert body("blueberry", *touches) == "==blue==berry ^b-1\n"


def test_a_long_quote_is_cut_in_the_title_of_the_note_only():
    quote = "word " * 11 + "123456"
    text = render_note(Draft(article(quote), highlights=(highlight("a", 1, quote, "Hm."),)), SAVED, NO_TEMPLATES)
    title = text.partition("> [!note] ")[2].partition("\n")[0]
    assert title == "word " * 11 + "1234…" and len(title) == 60
    assert f"- {quote} [[#^b-1|Go to text]]\n" in text


def test_a_quote_is_text_and_not_markdown():
    text = body("```\n# Vec<T> *x* a_b\n```", highlight("a", 1, "# Vec<T> *x* a_b", "Hm."))
    assert r"> [!note] \# Vec\<T> \*x\* a\_b" in text


def test_a_highlight_that_the_article_lost_has_no_link():
    note = render_note(Draft(article("One."), highlights=(highlight("a", 9, "gone", "Hm."),)), SAVED, NO_TEMPLATES)
    assert "## Highlights\n\n- gone\n\t- Note: Hm.\n\n## Article\n\nOne.\n" in note


def test_a_section():
    highlights = [highlight("b", 2, "two", "More."), highlight("a", 1, "one")]
    assert render_section(SAVED, "General.\n", highlights) == (
        "\n## Added 2026-12-24\n\n### Notes\n\nGeneral.\n\n### Highlights\n\n- one\n- two\n\t- Note: More.\n"
    )
    assert render_section(SAVED, "", highlights[1:]) == "\n## Added 2026-12-24\n\n### Highlights\n\n- one\n"
    assert render_section(SAVED, "General.", []) == "\n## Added 2026-12-24\n\n### Notes\n\nGeneral.\n"


def test_a_section_with_a_summary_and_tags():
    assist = Assist("Short.", ("sqlite", "dev/tools"), "gemma4:e4b")
    assert render_section(SAVED, "General.", [], assist) == (
        "\n## Added 2026-12-24\n\n### Summary\n\n> Written by gemma4:e4b. Short.\n\n"
        "### Tags\n\n#sqlite #dev/tools\n\n### Notes\n\nGeneral.\n"
    )
    assert render_section(SAVED, "", [], replace(assist, summary="")) == (
        "\n## Added 2026-12-24\n\n### Tags\n\n#sqlite #dev/tools\n"
    )


def test_a_summary_is_text_and_not_markdown():
    """The model can repeat what the article says, for example a tag."""
    assist = Assist(
        "Use #tags and [[links]]. ==Marks== and %%hidden%% <b>text</b>\n# Head\n- *a* `b` ^[c]", (), "org/a_b"
    )
    quote = (
        r"> Written by org/a\_b. Use \#tags and \[\[links\]\]. \==Marks\== and \%%hidden\%% \<b>text\</b> "
        r"\# Head - \*a\* \`b\` ^\[c\]"
    )
    assert f"\n## Summary\n\n{quote}\n\n" in render_note(Draft(article(), assist=assist), SAVED, NO_TEMPLATES)
    assert f"\n### Summary\n\n{quote}\n" in render_section(SAVED, "", [], assist)


def test_your_template_replaces_the_built_in_one(tmp_path):
    (tmp_path / "article.md.j2").write_text("{{ title }} ({{ saved }}): {{ highlights | length }}\n{{ article }}")
    assert render_note(Draft(article("Text.")), SAVED, tmp_path) == "Why SQLite is enough (2026-12-24): 0\nText."


@pytest.mark.parametrize("template", ["{% if %}", "{{ no_such_name }}", "{{ title / 2 }}"])
def test_a_mistake_in_your_template_gives_one_line(tmp_path, template):
    (tmp_path / "article.md.j2").write_text(template)
    with pytest.raises(ConfigError) as error:
        render_note(Draft(article()), SAVED, tmp_path)
    assert "article.md.j2" in str(error.value) and "\n" not in str(error.value)


@pytest.mark.parametrize(
    ("text", "quote"),
    [
        ("The sum $x + 1$ is small.", "x + 1"),
        ("See https://a.example/python/x for more.", "python"),
        ("See [[Page name]] for more.", "Page name"),
    ],
)
def test_a_mark_does_not_break_maths_an_address_or_a_wikilink(text, quote):
    start = text.index(quote)
    note = render_note(
        Draft(article(text), highlights=(Highlight("a", 1, start, start + 5, quote),)), SAVED, NO_TEMPLATES
    )
    assert f"\n{text} ^b-1\n" in note


def test_a_quote_that_starts_with_a_number_does_not_start_a_list():
    note = render_note(Draft(article(), highlights=(Highlight("a", 1, 0, 9, "2026. A year"),)), SAVED, NO_TEMPLATES)
    assert "\n- 2026\\. A year [[" in note
