"""`t` and `T` in an article: the request for a summary, and the line that edits the tags."""

import re
from dataclasses import replace

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from smolreader import labels
from smolreader.api import ConfigError, Reader
from smolreader.assist import AssistCall, Assisted, AssistFailed, clean_tags, merged
from smolreader.model import Assist
from smolreader.store.drafts import Draft
from smolreader.tui.screens.base import ArticleKeys
from smolreader.tui.theme import colors
from smolreader.tui.widgets.reading import ReadingView


class SummaryKeys(ArticleKeys):
    BINDINGS = [Binding("t", "summary"), Binding("T", "tags")]

    def __init__(self, reader: Reader) -> None:
        super().__init__(reader)
        self.call: AssistCall | None = None
        """The request that runs. The reply of another one does not count."""

    @property
    def draft(self) -> Draft | None:
        """The article on the screen."""
        raise NotImplementedError

    def call_changed(self) -> None:
        """A request started or ended."""
        raise NotImplementedError

    def set_assist(self, assist: Assist) -> None:
        """Stores it and shows it."""
        raise NotImplementedError

    def on_unmount(self) -> None:
        """You can also quit."""
        self._cancel()

    def action_summary(self) -> None:
        if not self.draft or self.call:
            return
        try:
            self.call = call = self.reader.assist_call(self.draft.article)
        except ConfigError as error:
            self.main.say(str(error), error=True)
            return
        self.call_changed()
        self.main.in_background(call.run, lambda result: self._ended(call, result))

    def _ended(self, call: AssistCall, result: Assisted) -> None:
        if self.call is not call or not self.draft:
            return
        self.call = None
        self.call_changed()
        if isinstance(result, AssistFailed):
            self.main.say(labels.no_summary(result.reason, call.ollama.model, call.ollama.base_url), error=True)
            return
        self.set_assist(merged(result, self.draft.assist))
        if self.query_one(ReadingView).scroll_offset.y:
            self.main.say("Summary ready")

    def stop_summary(self) -> None:
        self._cancel()
        self.call_changed()

    def _cancel(self) -> None:
        """Does not wait for the end of the request, because that can take seconds."""
        if self.call:
            self.call.cancel()
            self.call = None

    def action_tags(self) -> None:
        if self.draft:
            tags = self.draft.assist.tags if self.draft.assist else ()
            self.app.push_screen(TagsScreen(" ".join(tags)), self._tagged)

    def _tagged(self, typed: str | None) -> None:
        if typed is not None and self.draft:
            tags = clean_tags(re.split(r"[\s,]+", typed), self.reader.known_tags())
            self.set_assist(replace(self.draft.assist or Assist("", (), ""), tags=tags))


class TagsScreen(ModalScreen[str | None]):
    """One line in the place of the footer. Gives what you typed, or None when you changed nothing."""

    CSS = """
    TagsScreen { align: left bottom; background: $background 0%; }
    TagsScreen > Horizontal { height: 1; padding: 0 1; background: $panel; }
    TagsScreen Input { width: 1fr; height: 1; border: none; padding: 0; background: $panel; }
    TagsScreen Static { width: auto; }
    """
    BINDINGS = [Binding("escape", "dismiss(None)")]

    def __init__(self, tags: str) -> None:
        super().__init__()
        self._tags = tags

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Static(Text("Tags  ", f"bold {colors.foreground}"))
            yield Input(self._tags, select_on_focus=False)
            yield Static(Text("  Enter: save  Esc: cancel", colors.muted))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(None if event.value == self._tags else event.value)
