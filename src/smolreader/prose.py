"""What the reader shows for each block of an article: plain text, with styles and line starts beside it.

The positions of a highlight count in `Prose.text`. It has no Markdown marks, no bullets and no line wraps, so the
positions do not change with the size of the terminal.
"""

import html
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from urllib.parse import urljoin

from smolreader.blocks import Kind, with_tokens
from smolreader.text import clean_text
from smolreader.urls import is_web_url

if TYPE_CHECKING:
    from smolreader.blocks import Token

Look = Literal["bold", "italic", "strike", "code", "image", "link"]

TAB = "    "
BULLET = "• "
BAR = "│ "

_LOOKS: dict[str, Look] = {"strong": "bold", "em": "italic", "s": "strike", "link": "link"}
_TAG = re.compile(r"<!--.*?-->|<[^>]*>", re.DOTALL)
_LINE_END = re.compile(r"</(?:tr|p|li|h[1-6]|div|figcaption|summary)\s*>|<br\b[^>]*>", re.IGNORECASE)
_CELL_END = re.compile(r"</t[dh]\s*>", re.IGNORECASE)
_SRC = re.compile(r"""<(?:iframe|video|audio|source|embed)\b[^>]*?\bsrc\s*=\s*["']?([^"'\s>]+)""", re.IGNORECASE)


@dataclass(frozen=True)
class Span:
    """`url` is the full address of a link or an image."""

    start: int
    end: int
    look: Look
    url: str = ""


@dataclass(frozen=True)
class Line:
    """A line before it wraps. `first` goes before it, and `rest` before each line that it wraps to. Both have the same
    width. `cells` are positions in the text: one for each column in a table, and none in an empty line.
    """

    cells: tuple[tuple[int, int], ...] = ()
    first: str = ""
    rest: str = ""


@dataclass(frozen=True)
class Prose:
    """`number` is the number of the block, or 0 for text that is not in the article."""

    number: int
    kind: Kind | Literal["label", "note", "tags"]
    text: str
    lines: tuple[Line, ...]
    spans: tuple[Span, ...] = ()


def _clean(text: str) -> str:
    """The parser turns `&#10;` in the text of a page into a line break, after `extract.py` removed the others."""
    return clean_text(re.sub(r"[\t\r\n]", " ", text))


def to_prose(markdown: str, url: str) -> list[Prose]:
    """`url` is the address of the article. Links in the article can start from it."""
    return [_Walk(url).prose(block.number, block.kind, tokens) for block, tokens in with_tokens(markdown)]


def plain(kind: Literal["label", "note", "tags", "paragraph"], text: str, prefix: str = "") -> Prose:
    """Text that is not in the article, for example a summary. It is not Markdown."""
    lines = []
    at = 0
    for line in text.split("\n"):
        lines.append(Line(((at, at + len(line)),), prefix, prefix))
        at += len(line) + 1
    return Prose(0, kind, text, tuple(lines))


@dataclass
class _Start:
    """What a list or a quote puts before its lines."""

    first: str
    rest: str


class _Walk:
    def __init__(self, url: str) -> None:
        self._url = url
        self._text = ""
        self._lines: list[Line] = []
        self._spans: list[Span] = []
        self._starts: list[_Start] = []
        self._numbers: list[int | None] = []

    def prose(self, number: int, kind: Kind, tokens: Iterable[Token]) -> Prose:
        row: list[tuple[int, int]] | None = None
        for token in tokens:
            match token.type:
                case "bullet_list_open":
                    self._numbers.append(None)
                case "ordered_list_open":
                    self._numbers.append(int(token.attrs.get("start", 1)))
                case "bullet_list_close" | "ordered_list_close":
                    self._numbers.pop()
                case "list_item_open":
                    self._starts.append(self._item())
                case "blockquote_open":
                    self._gap()
                    self._starts.append(_Start(BAR, BAR))
                case "list_item_close" | "blockquote_close":
                    self._starts.pop()
                case "paragraph_open" | "heading_open" | "table_open" | "hr" if not token.hidden:
                    self._gap()
                case "tr_open":
                    row = []
                case "th_close" if row:
                    self._spans.append(Span(*row[-1], "bold"))
                case "tr_close":
                    self._add(row or [])
                    row = None
                case "inline":
                    cells = self._inline(token.children or [], in_table=row is not None)
                    if row is not None:
                        row += cells
                        continue
                    for cell in cells:
                        self._add([cell])
                case "fence" | "code_block":
                    self._gap()
                    for line in token.content.rstrip("\n").split("\n"):
                        self._add([self._write(line.replace("\t", TAB))])
                case "html_block":
                    self._gap()
                    self._html(token.content)
        return Prose(number, kind, self._text, tuple(self._lines), tuple(self._spans))

    def _item(self) -> _Start:
        number = self._numbers[-1]
        if number is None:
            return _Start(BULLET, " " * len(BULLET))
        self._numbers[-1] = number + 1
        return _Start(f"{number}. ", " " * len(f"{number}. "))

    def _gap(self) -> None:
        if self._lines:
            before = "".join(start.rest for start in self._starts)
            self._lines.append(Line((), before, before))

    def _add(self, cells: Sequence[tuple[int, int]]) -> None:
        first = "".join(start.first for start in self._starts)
        for start in self._starts:
            start.first = start.rest
        self._lines.append(Line(tuple(cells), first, "".join(start.rest for start in self._starts)))

    def _write(self, text: str) -> tuple[int, int]:
        """Starts a new line of text."""
        if self._text:
            self._text += "\n"
        start = len(self._text)
        self._text += text
        return start, len(self._text)

    def _html(self, source: str) -> None:
        lines = [_CELL_END.sub(" | ", line) for line in _LINE_END.split(source)]
        texts = [" ".join(_clean(html.unescape(_TAG.sub(" ", line))).split()).strip("| ") for line in lines]
        if any(texts):
            for text in filter(None, texts):
                self._add([self._write(text)])
        elif url := self._embedded(source):
            start, end = self._write(f"[embed: {url}]")
            self._spans.append(Span(start, end, "link", url))
            self._add([(start, end)])

    def _inline(self, tokens: Sequence[Token], in_table: bool = False) -> list[tuple[int, int]]:
        """Writes the text, and gives the position of each line. A line break in a table is a space, because a
        row is one line.
        """
        start, _ = self._write("")
        lines: list[tuple[int, int]] = []
        opened: list[tuple[str, int, str]] = []
        for token in tokens:
            name = token.type.removesuffix("_open").removesuffix("_close")
            at = len(self._text)
            match token.type:
                case "text":
                    self._text += _clean(token.content)
                case "code_inline":
                    self._text += _clean(token.content)
                    self._spans.append(Span(at, len(self._text), "code"))
                case "image":
                    alt = _clean("".join(child.content for child in token.children or [])).strip()
                    self._text += f"[image: {alt}]" if alt else "[image]"
                    self._spans.append(Span(at, len(self._text), "image", self._address(str(token.attrs["src"]))))
                case "softbreak":
                    self._text += " "
                case "hardbreak" | "html_inline" if token.type == "hardbreak" or token.content.startswith("<br"):
                    if in_table:
                        self._text += " "
                    else:
                        lines.append((start, at))
                        self._text += "\n"
                        start = at + 1
                case "html_inline" if url := self._embedded(token.content):
                    self._text += f"[embed: {url}]"
                    self._spans.append(Span(at, len(self._text), "link", url))
                case _ if token.nesting == 1:
                    opened.append((name, at, self._address(str(token.attrs.get("href", "")))))
                case _ if token.nesting == -1 and opened:
                    _, begin, url = opened.pop()
                    self._spans.append(Span(begin, at, _LOOKS[name], url))
        return [*lines, (start, len(self._text))]

    def _embedded(self, source: str) -> str:
        found = _SRC.search(source)
        return self._address(html.unescape(found[1])) if found else ""

    def _address(self, href: str) -> str:
        if not href:
            return ""
        try:
            url = urljoin(self._url, href)
        except ValueError:
            return ""
        return url if is_web_url(url) else ""
