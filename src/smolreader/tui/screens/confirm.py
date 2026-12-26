from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Static

from smolreader.tui.theme import colors


class ConfirmScreen(ModalScreen[bool]):
    """One question in the place of the footer. It covers no text of the article."""

    CSS = """
    ConfirmScreen { align: left bottom; background: $background 0%; }
    ConfirmScreen > Static { width: 100%; height: 1; padding: 0 1; background: $panel; }
    """
    BINDINGS = [Binding("y", "dismiss(True)"), Binding("escape,n,q", "dismiss(False)")]

    def __init__(self, question: str, yes: str) -> None:
        super().__init__()
        self._question, self._yes = question, yes

    def compose(self) -> ComposeResult:
        text = Text(f"{self._question}  ", f"bold {colors.foreground}")
        yield Static(text.append(f"y: {self._yes}  Esc: cancel", f"not bold {colors.muted}"))
