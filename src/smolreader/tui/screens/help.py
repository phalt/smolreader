from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

from smolreader.tui.theme import colors

KEYS = {
    "List": [
        ("↑ ↓  j k", "move"),
        ("← →  Tab", "sites, articles"),
        ("Enter", "read"),
        ("s", "save to the vault"),
        ("l", "Later: add, remove"),
        ("x", "hide"),
        ("d", "discussion in the browser"),
        ("o", "page in the browser"),
        ("e", "saved file in $EDITOR"),
        ("/", "find a title"),
        ("r", "refresh"),
        ("a", "add a site"),
        ("c", "settings"),
        ("q", "quit"),
    ],
    "Article": [
        ("↑ ↓  j k", "scroll"),
        ("Space  PgUp", "page"),
        ("g G", "start, end"),
        ("v", "cursor, then select"),
        ("j k", "with a cursor: sentence"),
        ("w b", "in a selection: word"),
        ("h", "highlight, remove"),
        ("i", "inline note"),
        ("n", "note"),
        ("t", "summary and tags"),
        ("T", "edit the tags"),
        ("R", "get the page again"),
        ("Tab", "note, article"),
        ("s l d o e", "as in the list"),
        ("Esc", "end one step, back"),
    ],
}


class HelpScreen(ModalScreen[None]):
    CSS = """
    HelpScreen { align: center middle; }
    HelpScreen > VerticalScroll {
        width: 46; height: auto; max-height: 100%; padding: 0 2; background: $surface; border: round $primary;
        scrollbar-size-vertical: 1;
    }
    """
    BINDINGS = [Binding("escape,question_mark,q", "dismiss")]

    def compose(self) -> ComposeResult:
        text = Text()
        for number, (name, keys) in enumerate(KEYS.items()):
            text.append(f"{'\n' if number else ''}{name}\n", f"bold {colors.success}")
            for key, action in keys:
                text.append(f"{key:14}", colors.accent)
                text.append(f"{action}\n", colors.foreground)
        text.rstrip()
        with VerticalScroll():
            yield Static(text)
