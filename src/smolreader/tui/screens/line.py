from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import ModalScreen
from textual.suggester import Suggester
from textual.widgets import Input, Static

from smolreader.api import ConfigError
from smolreader.tui.theme import colors

if TYPE_CHECKING:
    from smolreader.tui.app import ReaderApp


class LineScreen(ModalScreen[None]):
    """One line of text in the place of the footer. It calls `use` with a line that you changed. When `use` raises
    ConfigError, you see why and the line stays open.
    """

    CSS = """
    LineScreen { align: left bottom; background: $background 0%; }
    LineScreen > Horizontal { height: 1; padding: 0 1; background: $panel; }
    LineScreen Input { width: 1fr; height: 1; border: none; padding: 0; background: $panel; }
    LineScreen Static { width: auto; }
    """
    BINDINGS = [Binding("escape", "dismiss"), Binding("tab", "complete")]

    def __init__(
        self,
        label: str,
        text: str,
        use: Callable[[str], None],
        keys: str = "Enter: save  Esc: cancel",
        suggester: Suggester | None = None,
    ) -> None:
        super().__init__()
        self._label, self._text, self._use, self._keys, self._suggester = label, text, use, keys, suggester

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Static(Text(f"{self._label}  ", f"bold {colors.foreground}"))
            yield Input(self._text, select_on_focus=False, suggester=self._suggester)
            yield Static(Text(f"  {self._keys}", colors.muted))

    def on_mount(self) -> None:
        """Textual shows the start of a long text, and the cursor is at the end."""
        box = self.query_one(Input)
        self.call_after_refresh(lambda: box.scroll_to(x=box.max_scroll_x, animate=False, force=True))

    def action_complete(self) -> None:
        box = self.query_one(Input)
        if box.cursor_at_end:
            box.action_cursor_right()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        try:
            if event.value != self._text:
                self._use(event.value)
        except ConfigError as error:
            cast("ReaderApp", self.app).say(str(error), error=True)
        else:
            self.dismiss()
