"""The article with a cursor that moves by sentence (D19)."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from itertools import islice
from typing import Literal

from rich.style import Style
from textual.binding import Binding
from textual.message import Message
from textual.selection import Selection

from smolreader.highlights import Range, stops, touched, trimmed, whole_letters, with_word
from smolreader.prose import Prose
from smolreader.tui.theme import colors
from smolreader.tui.widgets.article import ArticleView

CONTEXT_ROWS = 4
"""The rows that stay in view above and below the cursor when it moves."""


@dataclass(frozen=True)
class Cursor:
    at: Range
    selecting: bool = False


def _begin(part: Range) -> tuple[int, int]:
    return part.block, part.start


class ReadingView(ArticleView):
    BINDINGS = [Binding("v", "select"), Binding("w", "word(1)"), Binding("b", "word(-1)")]

    class Changed(Message):
        """The cursor or the mouse selection changed."""

    def __init__(self) -> None:
        super().__init__()
        self.cursor: Cursor | None = None
        self._stops: list[Range] = []

    @property
    def mode(self) -> Literal["reading", "cursor", "selecting", "mouse"]:
        if self.mouse_parts():
            return "mouse"
        return "reading" if self.cursor is None else "selecting" if self.cursor.selecting else "cursor"

    def parts(self) -> list[Range]:
        """What `h` and `i` act on."""
        return self.mouse_parts() or ([self.cursor.at] if self.cursor else [])

    def mouse_parts(self) -> list[Range]:
        if self.selected is None:
            return []
        parts = []
        for index, prose in enumerate(self.proses):
            if prose.number and (span := self.selected.get_span(index)):
                start, end = whole_letters(prose.text, span[0], len(prose.text) if span[1] == -1 else span[1])
                parts.append(trimmed(prose.number, prose.text, start, end))
        return [part for part in parts if part]

    def place(self, cursor: Cursor | None) -> None:
        self.cursor = cursor
        self._forget()
        self.post_message(self.Changed())

    def selection_updated(self, selection: Selection | None) -> None:
        super().selection_updated(selection)
        self.post_message(self.Changed())

    def unmark(self) -> None:
        """The cursor and the selection are positions in the text, so do this before a new article."""
        self.screen.clear_selection()
        self.selected = None  # Textual tells this widget only later.
        self.place(None)

    # Moves

    def action_lines(self, by: int) -> None:
        if self.cursor is None:
            super().action_lines(by)
            return
        here = bisect_right(self._stops, (self.cursor.at.block, self.cursor.at.start), key=_begin) - 1
        at = self._stops[max(0, min(here + by, len(self._stops) - 1))]
        self.place(Cursor(at))
        self._scroll_into_view(at)

    def action_select(self) -> None:
        self.screen.clear_selection()
        if self.cursor:
            self.place(Cursor(self.cursor.at, selecting=True))
        else:
            self.show_cursor()

    def show_cursor(self) -> None:
        if not self._stops:
            return
        at = self._first_in_view()
        self.place(Cursor(at))
        if not self._in_view(at):
            self._scroll_into_view(at)

    def action_word(self, by: int) -> None:
        if self.cursor and self.cursor.selecting:
            at = with_word(self.text_of(self.cursor.at.block), self.cursor.at, by)
            self.place(Cursor(at, selecting=True))
            self.reveal(replace(at, start=at.end - 1))

    # What is in view. A key never acts on text that you cannot see.

    def watch_scroll_y(self, old_value: float, new_value: float) -> None:
        super().watch_scroll_y(old_value, new_value)
        if self.cursor and not self._in_view(self.cursor.at):
            self.place(Cursor(self._first_in_view()))
        if not self.dragging and (parts := self.mouse_parts()) and not any(map(self._in_view, parts)):
            self.screen.clear_selection()

    def _go_back(self, place: tuple[Range, int] | None) -> None:
        super()._go_back(place)
        if self.cursor:
            self.reveal(self.cursor.at)

    def reveal(self, at: Range) -> None:
        """Scrolls only when the text is not in view, for example when the note box covers it. A new article can come
        between the key and this, and then the block can be gone.
        """
        if self._rows and at.block in self._index and not self._in_view(at):
            self._scroll_into_view(at)

    def _scroll_into_view(self, at: Range) -> None:
        first, last = self.rows_of(at)
        top, height = self.scroll_offset.y, self.size.height
        context = min(CONTEXT_ROWS, height // 4)
        if last + context >= top + height:
            top = min(last + context - height + 1, first)
        elif first - context < top:
            top = first - context
        self.scroll_to(y=max(0, top), animate=False, immediate=True)

    def _in_view(self, at: Range) -> bool:
        first, last = self.rows_of(at)
        top = self.scroll_offset.y
        return top <= last and first < top + self.size.height

    def _first_in_view(self) -> Range:
        """The first sentence that starts in view. A long one can start above and end below."""
        for index, row, _ in islice(self._rows, self.scroll_offset.y, None):
            if (number := self.proses[index].number) and row.pieces:
                after = bisect_left(self._stops, (number, row.pieces[0].start), key=_begin)
                near = self._stops[after : after + 1] + self._stops[max(0, after - 1) : after]
                return next((stop for stop in near if self._in_view(stop)), near[0])
        return self._stops[-1]

    # What it draws

    def laid_out(self) -> None:
        self._stops = [stop for prose in self.proses for stop in stops(prose)]

    def _style_over(self, prose: Prose) -> list[tuple[Style, int, int]]:
        if self.cursor is None or self.cursor.at.block != prose.number:
            return []
        at = self.cursor.at
        on_highlight = touched(self._highlights.get(prose.number, ()), at)
        colour = colors.speaker if self.cursor.selecting else colors.accent if on_highlight else colors.foreground
        return [(Style(color=colors.background, bgcolor=colour), at.start, at.end)]
