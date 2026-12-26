"""The last line of an article: the face of Smol and the keys."""

from typing import Literal

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Static

from smolreader.tui.theme import colors
from smolreader.tui.widgets.smol import Face

KEYS = {
    "reading": "Esc: back  v: highlight  n: note  s: save  t: summary  ?: help",
    "summarising": "Esc: stop summary  v: highlight  n: note  s: save  ?: help",
    "cursor": "j k: sentence  {h}  i: inline note  v: select  Esc: done",
    "selecting": "w b: word  {h}  i: inline note  Esc: cancel",
    "mouse": "{h}  i: inline note  Esc: cancel",
    "elsewhere": "Esc: cancel",
    "beside": "Esc: close note  Tab: write  v: highlight  s: save",
    "writing": "Esc: done  Tab: article",
}


class KeyBar(Horizontal):
    DEFAULT_CSS = """
    KeyBar { height: 1; padding: 0 1; }
    KeyBar > #keys { width: 1fr; }
    """

    def compose(self) -> ComposeResult:
        yield Face()
        yield Static(id="keys")

    def show(self, mode: str, h: Literal["highlight", "remove"]) -> None:
        text = KEYS[mode].format(h=f"h: {h}")
        self.query_one("#keys", Static).update(Text(text, colors.muted, no_wrap=True))
