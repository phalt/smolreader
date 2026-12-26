"""The panel beside the article: the general note and the highlights, or the box that you write a note in."""

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.message import Message
from textual.widgets import Static, TextArea

from smolreader.highlights import in_order
from smolreader.store.drafts import Draft
from smolreader.tui.theme import colors


class NotesPanel(Vertical):
    DEFAULT_CSS = """
    NotesPanel { width: 24; padding: 0 1; border-left: solid $panel; display: none; }
    NotesPanel.wide { width: 32; }
    NotesPanel.shown, NotesPanel.writing { display: block; }
    NotesPanel VerticalScroll {
        scrollbar-size-vertical: 1; scrollbar-color: $panel; scrollbar-background: $background;
    }
    NotesPanel Static { height: auto; }
    NotesPanel > #label { max-height: 3; }
    NotesPanel > #label, NotesPanel > TextArea { display: none; }
    NotesPanel.writing > VerticalScroll { display: none; }
    NotesPanel.writing > #label, NotesPanel.writing > TextArea { display: block; }
    NotesPanel > TextArea {
        height: 1fr; padding: 0; background: $background; color: $foreground; scrollbar-size-vertical: 1;
    }
    NotesPanel > TextArea, NotesPanel > TextArea:focus { border: none; }
    """

    class Written(Message):
        """You typed in the box."""

    def __init__(self) -> None:
        super().__init__()
        self._box = TextArea(soft_wrap=True, show_line_numbers=False, highlight_cursor_line=False)

    def compose(self) -> ComposeResult:
        with VerticalScroll(can_focus=False):
            yield Static(id="read")
        yield Static(id="label")
        yield self._box

    @property
    def writing(self) -> bool:
        return self.has_class("writing")

    @property
    def focused(self) -> bool:
        return self.writing and self._box.has_focus

    @property
    def text(self) -> str:
        """Also while the app stops."""
        return self._box.text

    def show(self, draft: Draft) -> None:
        text = Text(style=colors.foreground)
        if draft.note.strip():
            text.append("Note\n", f"bold {colors.bookmark}").append(f"{draft.note.strip()}\n\n")
        if draft.highlights:
            text.append(f"Highlights {len(draft.highlights)}\n", f"bold {colors.bookmark}")
            text.append("\n\n".join(highlight.quote for highlight in in_order(draft.highlights)))
        self.query_one("#read", Static).update(text)
        self.set_class(bool(text), "shown")

    def write(self, label: str, text: str) -> None:
        self.query_one("#label", Static).update(Text(label, f"bold {colors.bookmark}", overflow="ellipsis"))
        self._box.text = text
        self._box.move_cursor(self._box.document.end)
        self.add_class("writing")
        self._box.focus()

    def close(self) -> None:
        self.remove_class("writing")

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        event.stop()
        self.post_message(self.Written())
