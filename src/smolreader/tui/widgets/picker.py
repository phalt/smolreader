"""A list with a cursor. The sidebar and the articles are two of them."""

from collections.abc import Sequence

from rich.text import Text
from textual.binding import Binding
from textual.events import Click
from textual.geometry import Size
from textual.message import Message
from textual.scroll_view import ScrollView
from textual.strip import Strip

from smolreader.tui.theme import colors


class Picker[T](ScrollView, can_focus=True):
    """An item of None is an empty row that the cursor skips."""

    DEFAULT_CSS = """
    Picker {
        overflow-x: hidden; scrollbar-size-vertical: 0;
    }
    """
    BINDINGS = [
        Binding("j,down", "move(1)"),
        Binding("k,up", "move(-1)"),
        Binding("space,pagedown", "page(1)"),
        Binding("pageup", "page(-1)"),
        Binding("home,g", "page(-9999)"),
        Binding("end,G", "page(9999)"),
        Binding("enter", "choose"),
    ]

    class Moved(Message):
        def __init__(self, picker: Picker) -> None:
            super().__init__()
            self.picker = picker

        @property
        def control(self) -> Picker:
            return self.picker

    class Chosen(Moved):
        pass

    def __init__(self, *, id: str) -> None:
        super().__init__(id=id)
        self.items: Sequence[T | None] = ()
        self.cursor = 0
        self.empty = ""

    def draw(self, item: T, selected: bool, width: int) -> Text:
        raise NotImplementedError

    @property
    def current(self) -> T | None:
        return self.items[self.cursor] if self.cursor < len(self.items) else None

    def show(self, items: Sequence[T | None], cursor: int) -> None:
        self.items = items
        self.virtual_size = Size(self.size.width, len(items))
        self.cursor = max(0, min(cursor, len(items) - 1))
        self._keep_in_view()
        self.refresh()

    def render_line(self, y: int) -> Strip:
        width = self.size.width
        y += self.scroll_offset.y
        item = self.items[y] if y < len(self.items) else None
        if item is not None:
            text = self.draw(item, y == self.cursor, width)
        else:
            text = Text(self.empty if y == 0 and not self.items else "", colors.dim)
        text.truncate(width, overflow="ellipsis")
        text.end = ""
        # Rich draws a text with no spans without its style.
        text.stylize_before(self.rich_style + self.app.console.get_style(text.style))
        return Strip(text.render(self.app.console)).adjust_cell_length(width, self.rich_style)

    def on_focus(self) -> None:
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    def on_resize(self) -> None:
        self.virtual_size = Size(self.size.width, len(self.items))
        self._keep_in_view()

    def _keep_in_view(self) -> None:
        top, height = self.scroll_offset.y, self.size.height
        if self.cursor < top:
            self.scroll_to(y=self.cursor, animate=False)
        elif height and self.cursor >= top + height:
            self.scroll_to(y=self.cursor - height + 1, animate=False)

    def go_to(self, index: int) -> None:
        if index != self.cursor:
            self.cursor = index
            self._keep_in_view()
            self.refresh()
            self.post_message(self.Moved(self))

    def action_move(self, by: int) -> None:
        index = self.cursor + by
        while 0 <= index < len(self.items):
            if self.items[index] is not None:
                self.go_to(index)
                return
            index += by

    def action_page(self, by: int) -> None:
        if self.items:
            index = self.cursor + by * max(1, self.size.height - 1)
            index = max(0, min(index, len(self.items) - 1))
            self.go_to(index if self.items[index] is not None else index - 1)

    def action_choose(self) -> None:
        if self.current is not None:
            self.post_message(self.Chosen(self))

    def on_click(self, event: Click) -> None:
        """A click moves the cursor. A click on the cursor opens the item."""
        index = event.y + self.scroll_offset.y
        if index >= len(self.items) or self.items[index] is None:
            return
        if index == self.cursor:
            self.action_choose()
        else:
            self.go_to(index)
