from collections.abc import Callable, Sequence
from typing import NamedTuple

from rich.cells import cell_len
from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Static

from smolreader.tui.theme import colors
from smolreader.tui.widgets.picker import Picker

LEFT = 32
BORDER = 4
"""With the padding, at both sides."""


class Choice(NamedTuple):
    value: object
    label: str


class Choices(Picker[Choice]):
    def draw(self, item: Choice, selected: bool, width: int) -> Text:
        style = Style(color=colors.accent if selected else colors.foreground, bold=selected)
        return Text(("› " if selected else "  ") + item.label, style)


class ChoiceScreen(ModalScreen[Choice | None]):
    """A list beside the settings. You still see the row and Smol. It calls `moved` with the choice under the cursor."""

    CSS = """
    ChoiceScreen { background: $background 0%; }
    ChoiceScreen #box {
        margin: 1 0 1 32; width: auto; max-width: 100%; height: auto; max-height: 100%; padding: 0 1;
        background: $surface; border: round $primary; border-title-color: $primary; border-title-style: bold;
    }
    ChoiceScreen Choices { width: 20; min-width: 20; max-width: 100%; height: auto; min-height: 1; max-height: 1fr; }
    ChoiceScreen #keys { dock: bottom; background: $background; }
    """
    BINDINGS = [Binding("escape", "dismiss(None)")]

    def __init__(self, label: str, moved: Callable[[Choice], None]) -> None:
        super().__init__()
        self._moved = moved
        self._box = Vertical(id="box")
        self._box.border_title = label
        self.choices = Choices(id="choices")
        self.choices.empty = "Loading"

    def compose(self) -> ComposeResult:
        with self._box:
            yield self.choices
        yield Static(Text("Enter: choose  Esc: cancel", colors.muted), classes="bar", id="keys")

    def show(self, choices: Sequence[Choice], value: object) -> None:
        """The cursor starts on `value`."""
        width = max(cell_len(choice.label) for choice in choices) + 2
        self.choices.styles.width = width
        self._box.styles.margin = (1, 0, 1, max(0, min(LEFT, self.app.size.width - width - BORDER)))
        self.choices.show(choices, next((at for at, choice in enumerate(choices) if choice.value == value), 0))

    def on_picker_moved(self, event: Picker.Moved) -> None:
        if choice := self.choices.current:
            self._moved(choice)

    def on_picker_chosen(self, event: Picker.Chosen) -> None:
        self.dismiss(self.choices.current)
