"""The article with a cursor that moves by sentence (D19)."""

from bisect import bisect_right
from dataclasses import dataclass
from typing import Literal

from rich.style import Style
from textual.binding import Binding
from textual.message import Message
from textual.selection import Selection

from smolreader.highlights import Range, stops, touched, trimmed, with_word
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
        self._moving = False

    @property
    def mode(self) -> Literal["reading", "cursor", "selecting", "mouse"]:
        if self.mouse_parts():
            return "mouse"
        return "reading" if self.cursor is None else "selecting" if self.cursor.selecting else "cursor"

    def parts(self) -> list[Range]:
        """What `h` and `i` act on."""
        return self.mouse_parts() or ([self.cursor.at] if self.cursor else [])

    def mouse_parts(self) -> list[Range]:
        selection = self.text_selection
        if selection is None:
            return []
        parts = []
        for index, prose in enumerate(self.proses):
            if prose.number and (span := selection.get_span(index)):
                start, end = span
                parts.append(trimmed(prose.number, prose.text, start, len(prose.text) if end == -1 else end))
        return [part for part in parts if part]

    def place(self, cursor: Cursor | None) -> None:
        self.cursor = cursor
        self._forget()
        self.post_message(self.Changed())

    def selection_updated(self, selection: Selection | None) -> None:
        super().selection_updated(selection)
        self.post_message(self.Changed())

    # Moves

    def action_lines(self, by: int) -> None:
        if self.cursor is None:
            super().action_lines(by)
            return
        here = bisect_right(self._stops, (self.cursor.at.block, self.cursor.at.start), key=_begin) - 1
        at = self._stops[max(0, min(here + by, len(self._stops) - 1))]
        self.place(Cursor(at))
        self._show_cursor(at)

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
            self._show_cursor(at)

    def action_word(self, by: int) -> None:
        if self.cursor and self.cursor.selecting:
            self.place(Cursor(with_word(self.text_of(self.cursor.at.block), self.cursor.at, by), selecting=True))

    # What is in view

    def watch_scroll_y(self, old_value: float, new_value: float) -> None:
        """When you scroll away from the cursor, it goes to the first sentence in view. A key then never acts on text
        that you cannot see.
        """
        super().watch_scroll_y(old_value, new_value)
        if self.cursor and not self._moving and not self._in_view(self.cursor.at):
            self.place(Cursor(self._first_in_view()))

    def _show_cursor(self, at: Range) -> None:
        first, last = self.rows_of(at)
        top, height = self.scroll_offset.y, self.size.height
        context = min(CONTEXT_ROWS, height // 4)
        if last + context >= top + height:
            top = min(last + context - height + 1, first)
        elif first - context < top:
            top = first - context
        self._moving = True
        self.scroll_to(y=max(0, top), animate=False, immediate=True)
        self._moving = False

    def _in_view(self, at: Range) -> bool:
        first, last = self.rows_of(at)
        top = self.scroll_offset.y
        return top <= last and first < top + self.size.height

    def _first_in_view(self) -> Range:
        """The first sentence that starts in view. A long one can start above and end below."""
        top = self.scroll_offset.y
        starting = next((stop for stop in self._stops if self.rows_of(stop)[0] >= top), None)
        if starting and self._in_view(starting):
            return starting
        return next((stop for stop in self._stops if self._in_view(stop)), starting or self._stops[-1])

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
