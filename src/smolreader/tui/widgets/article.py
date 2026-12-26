"""The article in the reader. A mouse selection gives `Offset(position in Prose.text, index in the list of Prose)`."""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import replace

from rich.cells import cell_len, split_graphemes
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual.binding import Binding
from textual.events import Resize
from textual.geometry import Offset, Size
from textual.scroll_view import ScrollView
from textual.selection import Selection
from textual.strip import Strip
from textual.widget import Widget

from smolreader.highlights import Range
from smolreader.model import Highlight
from smolreader.prose import Prose
from smolreader.tui.layout import Row, to_rows
from smolreader.tui.theme import colors
from smolreader.tui.widgets.looks import look_of, prefix_style, style_of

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
        self.proses: Sequence[Prose] = ()
        self._highlights: Mapping[int, Sequence[Highlight]] = {}
        self._rows: list[tuple[int, Row, int]] = []
        """The index of the block, the row, and the position in the text where the row starts."""
        self._first_row: list[int] = []
        self._kept: tuple[int, tuple[Range, int]] | None = None
        """The place that the last layout kept, and where it put the view."""
        self._index: dict[int, int] = {}
        """The index of each block of the article, by its number."""
        self.selected: Selection | None = None
        """The text that you selected with the mouse. It always has a start and an end."""
        self.dragging = False
        self._strips: dict[int, Strip] = {}
        self._texts: dict[int, Text] = {}
        self._theme = ""

    def show(self, proses: Sequence[Prose], highlights: Sequence[Highlight] = ()) -> None:
        """The line that you read stays where it is, also when a note above it goes or comes."""
        same, place = proses == self.proses, self._place()
        if not same:
            self.selected = self._moved(self.selected, proses)
            place, self._kept = self._near(place, proses), None
        self.proses = proses
        by_block: dict[int, list[Highlight]] = {}
        for highlight in highlights:
            by_block.setdefault(highlight.block, []).append(highlight)
        self._highlights = by_block
        if same:
            self._forget()
        else:
            self._lay_out()
            self._go_back(place)

    def _moved(self, selection: Selection | None, proses: Sequence[Prose]) -> Selection | None:
        at = {prose.number: index for index, prose in enumerate(proses) if prose.number}
        numbers = [(end, self.proses[end.y].number) for end in selection or () if end is not None]
        ends = [Offset(end.x, at[number]) for end, number in numbers if number]
        return Selection(*ends) if len(ends) == 2 else None

    def _near(self, place: tuple[Range, int] | None, proses: Sequence[Prose]) -> tuple[Range, int] | None:
        """In a new article, the text that you read can have another number. It can also be gone."""
        texts = {prose.number: prose.text for prose in proses if prose.number}
        if not place or not texts:
            return None
        at, row = place
        read = self.text_of(at.block)
        same = [number for number, text in texts.items() if text == read]
        return replace(at, block=min(same or texts, key=lambda number: abs(number - at.block))), row

    def on_resize(self, event: Resize) -> None:
        place = self._place()
        self._lay_out()
        self._go_back(place)

    def _place(self) -> tuple[Range, int] | None:
        """The first text of the article in view, and its row on the screen."""
        top = self.scroll_offset.y
        if not top:
            return None
        if self._kept and self._kept[0] == top:
            return self._kept[1]  # You did not scroll. The start of this row can be before the place that you read.
        for y in range(top, len(self._rows)):
            index, row, _ = self._rows[y]
            if (number := self.proses[index].number) and row.pieces:
                return Range(number, row.pieces[0].start, row.pieces[0].start + 1), y - top
        return None

    def _go_back(self, place: tuple[Range, int] | None) -> None:
        if place and self._rows:
            at, row = place
            self.scroll_to(y=max(0, self.rows_of(at)[0] - row), animate=False, immediate=True)
            self._kept = self.scroll_offset.y, place

    def text_of(self, block: int) -> str:
        return self.proses[self._index[block]].text

    def rows_of(self, part: Range) -> tuple[int, int]:
        """The first and the last row that show the part."""
        if not self._rows:
            return 0, 0  # The window is too narrow for one character.
        index = self._index[part.block]
        first = self._first_row[index]
        end = self._first_row[index + 1] if index + 1 < len(self._first_row) else len(self._rows)
        found = [
            y
            for y in range(first, end)
            if any(piece.start < part.end and part.start < piece.end for piece in self._rows[y][1].pieces)
        ]
        return (found[0], found[-1]) if found else (first, first)

    def laid_out(self) -> None:
        """The rows are new."""

    def _lay_out(self) -> None:
        width = min(self.scrollable_content_region.width, MAX_WIDTH)
        self._rows, self._first_row = [], []
        if width > 0:
            for index, prose in enumerate(self.proses):
                if self._rows and prose.kind != "note" and self.proses[index - 1].kind != "label":
                    # Textual selects one character more than the end, so the row is the end of the block above it.
                    self._rows.append((index - 1, Row(""), len(self.proses[index - 1].text)))
                self._first_row.append(len(self._rows))
                rows = [Row("─" * width)] if prose.kind == "rule" else to_rows(prose, width)
                at = 0
                for row in rows:
                    at = row.pieces[0].start if row.pieces else at
                    self._rows.append((index, row, at))
                    at = row.pieces[-1].end if row.pieces else at
        self._index = {prose.number: index for index, prose in enumerate(self.proses) if prose.number}
        self.laid_out()
        self.virtual_size = Size(self.scrollable_content_region.width, len(self._rows))
        self._forget()

    def _forget(self) -> None:
        self._strips.clear()
        self._texts.clear()
        self.refresh()

    # The mouse. Textual gives a selection with no end when the mouse leaves the widget, and selects everything on a
    # double click. Both would highlight text that you cannot see.

    def selection_updated(self, selection: Selection | None) -> None:
        self.dragging = selection is not None
        self.selected = self._with_ends(selection) if selection else None
        self._forget()

    def pointer_moved(self) -> None:
        """Outside this widget, a new position of the mouse is the same selection to Textual."""
        if self.dragging and self.text_selection and None in self.text_selection:
            self.selection_updated(self.text_selection)

    def _with_ends(self, selection: Selection) -> Selection | None:
        """The missing end is at the row of the mouse. A drag that starts outside the article selects nothing."""
        start, end = selection
        if start is not None and end is not None:
            return selection
        mouse, article = self.app.mouse_position, self.scrollable_content_region
        if (start is None and end is None) or not self._rows or mouse in article:
            return None
        row = max(0, min(mouse.y - article.y, article.height - 1)) + self.scroll_offset.y
        index, content, at = self._rows[min(row, len(self._rows) - 1)]
        after = content.pieces[-1].end if content.pieces else at
        if start is not None:
            last = Offset(after, index)
            return Selection(start, last) if start.transpose <= last.transpose else None
        return Selection(Offset(after if mouse.x >= article.right else at, index), end)

    def text_select_all(self) -> None:
        """A double click selects nothing."""

    @property
    def select_container(self) -> Widget:
        """What a triple click selects."""
        return self

    def get_selection(self, selection: Selection) -> tuple[str, str] | None:
        parts = []
        selection = self.selected or Selection(Offset(0, -1), Offset(0, -1))
        for index, prose in enumerate(self.proses):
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
            end = Offset(len(self.proses[-1].text), len(self.proses) - 1) if self.proses else None
            return Strip([_no_text(end), *Strip.blank(width, self.rich_style)])
        if y not in self._strips:
            self._strips[y] = self._strip(*self._rows[y]).extend_cell_length(width, self.rich_style)
        return self._strips[y]

    def _strip(self, index: int, row: Row, at: int) -> Strip:
        text = self._text(index)
        parts = [*_beside(row.prefix, self.rich_style + prefix_style(self.proses[index].kind), Offset(at, index))]
        x = cell_len(row.prefix)
        for piece in row.pieces:
            if piece.x > x:
                parts += _beside(" " * (piece.x - x), self.rich_style, Offset(at, index))
            content = text[piece.start : piece.end]
            content.end = ""
            strip = Strip(_measurable(content.render(self.app.console)), content.cell_len)
            parts += strip.apply_offsets(piece.start, index)
            x = piece.x + strip.cell_length
            at = piece.end
        return Strip(parts)

    def _text(self, index: int) -> Text:
        if index not in self._texts:
            prose = self.proses[index]
            text = Text(prose.text)
            text.stylize(self.rich_style + style_of(prose))
            for span in prose.spans:
                text.stylize(look_of(span.look, span.url), span.start, span.end)
            for highlight in self._highlights.get(prose.number, ()) if prose.number else ():
                text.stylize(Style(color=colors.background, bgcolor=colors.bookmark), highlight.start, highlight.end)
            for style, start, end in self._style_over(prose):
                text.stylize(style, start, end)
            if (selection := self.selected) and (chosen := selection.get_span(index)):
                start, end = chosen
                style = self.screen.get_component_rich_style("screen--selection")
                text.stylize(style, start, len(text) if end == -1 else end)
            self._texts[index] = text
        return self._texts[index]

    def _style_over(self, prose: Prose) -> list[tuple[Style, int, int]]:
        """A cursor over the highlights."""
        return []

    def _scroll_by(self, rows: int) -> None:
        self.scroll_to(y=self.scroll_offset.y + rows, animate=False)

    def action_lines(self, by: int) -> None:
        self._scroll_by(by * SCROLL_LINES)

    def action_pages(self, by: int) -> None:
        self._scroll_by(by * max(1, self.size.height - 2))

    def action_end(self, last: bool) -> None:
        self.scroll_to(y=self.max_scroll_y if last else 0, animate=False)


def _measurable(segments: Iterable[Segment]) -> Iterator[Segment]:
    """Textual counts the cells of a mouse position character by character. That is wrong after a letter with more than
    one character, such as an emoji, so such a letter ends its segment.
    """
    for text, style, _ in segments:
        start = 0
        if not text.isascii():
            for first, last, _ in split_graphemes(text)[0]:
                if last - first > 1:
                    yield Segment(text[start:last], style)
                    start = last
        if start < len(text) or not text:
            yield Segment(text[start:], style)


def _no_text(offset: Offset | None) -> Segment:
    """Gives a position to a row, for a mouse that is not on its text. Without one, Textual selects to the end."""
    return Segment("", Style.from_meta({"offset": offset}) if offset else Style.null())


def _beside(text: str, style: Style, offset: Offset) -> list[Segment]:
    """A bullet or a gap. The mouse gives the same position in each cell of it, because it is not in the article."""
    style += Style.from_meta({"offset": offset})
    return [*(Segment(char, style) for char in text), _no_text(offset)]
