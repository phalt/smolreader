"""The article in the reader. A mouse selection gives `Offset(position in Prose.text, index in the list of Prose)`."""

from collections.abc import Mapping, Sequence
from itertools import islice

from rich.cells import cell_len
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual.binding import Binding
from textual.events import Resize
from textual.geometry import Offset, Size
from textual.scroll_view import ScrollView
from textual.selection import Selection
from textual.strip import Strip

from smolreader.model import Highlight
from smolreader.prose import Look, Prose
from smolreader.tui.layout import Row, to_rows
from smolreader.tui.theme import colors

SCROLL_LINES = 3
MAX_WIDTH = 80
"""Longer lines are hard to read. `max-width` below adds the padding and the scroll bar."""


class ArticleView(ScrollView, can_focus=True):
    DEFAULT_CSS = """
    ArticleView {
        width: 1fr; max-width: 85; height: 1fr; padding: 0 1 0 3; overflow-x: hidden; overflow-y: scroll;
        scrollbar-size-vertical: 1; scrollbar-color: $panel; scrollbar-background: $background;
        scrollbar-color-hover: $primary; scrollbar-background-hover: $background;
        scrollbar-color-active: $primary; scrollbar-background-active: $background;
    }
    """
    BINDINGS = [
        Binding("j,down", "lines(1)"),
        Binding("k,up", "lines(-1)"),
        Binding("space,pagedown", "pages(1)"),
        Binding("pageup", "pages(-1)"),
        Binding("home,g", "end(False)"),
        Binding("end,G", "end(True)"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._proses: Sequence[Prose] = ()
        self._highlights: Mapping[int, Sequence[Highlight]] = {}
        self._rows: list[tuple[int, Row, int]] = []
        """The index of the block, the row, and the position in the text where the row starts."""
        self._first_row: list[int] = []
        self._strips: dict[int, Strip] = {}
        self._texts: dict[int, Text] = {}
        self._theme = ""

    def show(self, proses: Sequence[Prose], highlights: Sequence[Highlight] = ()) -> None:
        self._proses = proses
        by_block: dict[int, list[Highlight]] = {}
        for highlight in highlights:
            by_block.setdefault(highlight.block, []).append(highlight)
        self._highlights = by_block
        self._lay_out()

    def on_resize(self, event: Resize) -> None:
        """The line that you read stays at the top when the width changes."""
        top = self._rows[min(self.scroll_offset.y, len(self._rows) - 1)] if self._rows else None
        self._lay_out()
        if top is not None and self.scroll_offset.y and self._rows:
            index, _, start = top
            rows = islice(enumerate(self._rows), self._first_row[index], None)
            at = (y for y, (i, r, _) in rows if i > index or (r.pieces and r.pieces[0].end >= start))
            self.scroll_to(y=next(at, 0), animate=False)

    def _lay_out(self) -> None:
        width = min(self.scrollable_content_region.width, MAX_WIDTH)
        self._rows, self._first_row = [], []
        if width > 0:
            for index, prose in enumerate(self._proses):
                if self._rows and prose.kind != "note" and self._proses[index - 1].kind != "label":
                    # Textual selects one character more than the end, so the row is the end of the block above it.
                    self._rows.append((index - 1, Row(""), len(self._proses[index - 1].text)))
                self._first_row.append(len(self._rows))
                rows = [Row("─" * width)] if prose.kind == "rule" else to_rows(prose, width)
                at = 0
                for row in rows:
                    at = row.pieces[0].start if row.pieces else at
                    self._rows.append((index, row, at))
                    at = row.pieces[-1].end if row.pieces else at
        self.virtual_size = Size(self.scrollable_content_region.width, len(self._rows))
        self._forget()

    def _forget(self) -> None:
        self._strips.clear()
        self._texts.clear()
        self.refresh()

    def selection_updated(self, selection: Selection | None) -> None:
        self._forget()

    def get_selection(self, selection: Selection) -> tuple[str, str] | None:
        parts = []
        for index, prose in enumerate(self._proses):
            if span := selection.get_span(index):
                start, end = span
                parts.append(prose.text[start : None if end == -1 else end])
        return "\n\n".join(filter(None, parts)), "\n"

    def render_line(self, y: int) -> Strip:
        if self._theme != self.app.theme:
            self._theme = self.app.theme
            self._strips.clear()
            self._texts.clear()
        y += self.scroll_offset.y
        width = self.scrollable_content_region.width
        if y >= len(self._rows):
            end = Offset(len(self._proses[-1].text), len(self._proses) - 1) if self._proses else None
            return Strip([_no_text(end), *Strip.blank(width, self.rich_style)])
        if y not in self._strips:
            self._strips[y] = self._strip(*self._rows[y]).extend_cell_length(width, self.rich_style)
        return self._strips[y]

    def _strip(self, index: int, row: Row, at: int) -> Strip:
        text = self._text(index)
        parts = [*_beside(row.prefix, self.rich_style + _prefix_style(self._proses[index].kind), Offset(at, index))]
        x = cell_len(row.prefix)
        for piece in row.pieces:
            if piece.x > x:
                parts += _beside(" " * (piece.x - x), self.rich_style, Offset(at, index))
            content = text[piece.start : piece.end]
            content.end = ""
            strip = Strip(content.render(self.app.console), content.cell_len)
            parts += strip.apply_offsets(piece.start, index)
            x = piece.x + strip.cell_length
            at = piece.end
        return Strip(parts)

    def _text(self, index: int) -> Text:
        if index not in self._texts:
            prose = self._proses[index]
            text = Text(prose.text)
            text.stylize(self.rich_style + _style(prose))
            for span in prose.spans:
                text.stylize(_look(span.look, span.url), span.start, span.end)
            for highlight in self._highlights.get(prose.number, ()) if prose.number else ():
                text.stylize(Style(color=colors.background, bgcolor=colors.bookmark), highlight.start, highlight.end)
            if (selection := self.text_selection) and (chosen := selection.get_span(index)):
                start, end = chosen
                style = self.screen.get_component_rich_style("screen--selection")
                text.stylize(style, start, len(text) if end == -1 else end)
            self._texts[index] = text
        return self._texts[index]

    def _scroll_by(self, rows: int) -> None:
        self.scroll_to(y=self.scroll_offset.y + rows, animate=False)

    def action_lines(self, by: int) -> None:
        self._scroll_by(by * SCROLL_LINES)

    def action_pages(self, by: int) -> None:
        self._scroll_by(by * max(1, self.size.height - 2))

    def action_end(self, last: bool) -> None:
        self.scroll_to(y=self.max_scroll_y if last else 0, animate=False)


def _no_text(offset: Offset | None) -> Segment:
    """Gives a position to a row, for a mouse that is not on its text. Without one, Textual selects to the end."""
    return Segment("", Style.from_meta({"offset": offset}) if offset else Style.null())


def _beside(text: str, style: Style, offset: Offset) -> list[Segment]:
    """A bullet or a gap. The mouse gives the same position in each cell of it, because it is not in the article."""
    style += Style.from_meta({"offset": offset})
    return [*(Segment(char, style) for char in text), _no_text(offset)]


def _prefix_style(kind: str) -> Style:
    return Style(color=colors.speaker if kind == "note" else colors.dim)


def _style(prose: Prose) -> Style:
    match prose.kind:
        case "label":
            return Style(color=colors.success, bold=True)
        case "heading":
            return Style(color=colors.accent, bold=True)
        case "quote":
            return Style(color=colors.muted, italic=True)
        case "note":
            return Style(color=colors.speaker, italic=True)
        case "tags":
            return Style(color=colors.success)
        case "code":
            return Style(color=colors.accent_light)
        case _:
            return Style(color=colors.foreground)


def _look(look: Look, url: str) -> Style:
    match look:
        case "bold":
            return Style(bold=True)
        case "italic":
            return Style(italic=True)
        case "strike":
            return Style(strike=True)
        case "code":
            return Style(color=colors.accent_light)
        case "image":
            return Style(color=colors.dim, link=url or None)
        case "link":
            return Style(underline=True, link=url or None)
