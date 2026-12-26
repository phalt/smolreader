import pytest

from smolreader.prose import Prose, to_prose
from tests.demo import ARTICLE

URL = "https://blog.example/posts/one"


def shown(prose: Prose) -> list[str]:
    """Each line as the reader shows it when nothing wraps."""
    return [line.first + " | ".join(prose.text[start:end] for start, end in line.cells) for line in prose.lines]


def one(markdown: str) -> Prose:
    [prose] = to_prose(markdown, URL)
    return prose


def spans(prose: Prose) -> list[tuple[str, str]]:
    return [(prose.text[span.start : span.end], span.look) for span in prose.spans]


@pytest.mark.parametrize(
    ("markdown", "lines"),
    [
        ("Text on\ntwo lines.", ["Text on two lines."]),
        ("One  \ntwo<br>three", ["One", "two", "three"]),
        ("## A *big* head", ["A big head"]),
        ("- one\n- two\n\t- deep\n- three", ["• one", "• two", "  • deep", "• three"]),
        ("- one\n\n- two", ["• one", "  ", "• two"]),
        ("3. one\n4. two\n\n   more", ["3. one", "   ", "4. two", "   ", "   more"]),
        ("9. nine\n10. ten", ["9. nine", "10. ten"]),
        ("> one\n>\n> two\n> - item", ["│ one", "│ ", "│ two", "│ • item"]),
        ("- a\n\n  ```\n  x\n  ```", ["• a", "  ", "  x"]),
        ("```python\ndef f():\n\treturn 1\n\n```", ["def f():", "    return 1"]),
        ("| A | B |\n| - | - |\n| 1 | x<br>y |", ["A | B", "1 | x y"]),
        ("A ![photo](a.png) and ![](b.png)", ["A [image: photo] and [image]"]),
        ('<iframe src="https://v.example/1"></iframe>', ["[embed: https://v.example/1]"]),
        ("<details><b>More</b>\ntext</details>", ["More text"]),
        ("<div></div>", []),
        ("<table><tr><td colspan=2>A &amp; B</td></tr><tr><td>1</td><td>2</td></tr></table>", ["A & B", "1 | 2"]),
        ('See <video src="/v.mp4"></video>', ["See [embed: https://blog.example/v.mp4]"]),
        ("a&#10;b&#13;c&#x202e;d `x\ty` ![e&#10;f](g.png)", ["a b cd x y [image: e f]"]),
        ('<iframe src="http://[bad"></iframe>', []),
        ("H<sub>2</sub>O [red]x[/red]", ["H2O [red]x[/red]"]),
        ("[^2]: A footnote with text.", ["[^2]: A footnote with text."]),
    ],
)
def test_what_each_block_shows(markdown: str, lines: list[str]):
    assert shown(one(markdown)) == lines


def test_the_styles():
    prose = one("a **b *c*** `d` ~~e~~ ![f](f.png)")
    assert sorted(spans(prose)) == [
        ("[image: f]", "image"),
        ("b c", "bold"),
        ("c", "italic"),
        ("d", "code"),
        ("e", "strike"),
    ]
    assert spans(one("| A | B |\n| - | - |\n| 1 | 2 |")) == [("A", "bold"), ("B", "bold")]


@pytest.mark.parametrize(
    ("target", "url"),
    [
        ("https://x.example/a", "https://x.example/a"),
        ("/about", "https://blog.example/about"),
        ("two", "https://blog.example/posts/two"),
        ("mailto:jo@x.example", ""),
        ("ftp://x.example/a", ""),
    ],
)
def test_a_link_opens_only_a_web_address(target: str, url: str):
    [link] = one(f"[text](<{target}>)").spans
    assert (link.look, link.url) == ("link", url)


def test_the_numbers_are_the_numbers_of_the_blocks():
    proses = to_prose(ARTICLE, URL)
    assert [prose.number for prose in proses] == list(range(1, len(proses) + 1))
    assert [prose.kind for prose in proses] == [
        *("paragraph", "paragraph", "heading", "paragraph", "list", "list", "quote", "table", "code", "rule"),
        "paragraph",
    ]
