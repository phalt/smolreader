import re
from dataclasses import replace

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from smolreader import labels
from smolreader.api import ConfigError
from smolreader.assist import AssistCall, Assisted, AssistFailed, clean_tags, with_tags_of
from smolreader.model import Assist
from smolreader.tui.screens.open import OpenArticle
from smolreader.tui.theme import colors
from smolreader.tui.widgets.reading import ReadingView


class SummaryKeys(OpenArticle):
    BINDINGS = [Binding("t", "summary"), Binding("T", "tags")]

    def set_assist(self, assist: Assist) -> None:
        if self.draft:
            draft = replace(self.draft, assist=assist)
            self.store(draft, lambda: self.reader.drafts.save_assist(draft.article.key, assist))
            self.show_page()

    def action_summary(self) -> None:
        if not self.draft or self.request:
            return
        try:
            call = self.reader.assist_call(self.draft.article)
        except ConfigError as error:
            self.main.say(str(error), error=True)
            return
        self.start_request(call, call.run, lambda result: self._ended(call, result))

    def _ended(self, call: AssistCall, result: Assisted) -> None:
        if not self.draft:
            return
        if isinstance(result, AssistFailed):
            ollama = call.ollama
            self.main.say(labels.no_summary(result.reason, result.detail, ollama.model, ollama.base_url), error=True)
            return
        self.set_assist(with_tags_of(result, self.draft.assist))
        if self.query_one(ReadingView).scroll_offset.y:
            self.main.say("Summary ready")

    def action_tags(self) -> None:
        if self.draft:
            tags = self.draft.assist.tags if self.draft.assist else ()
            self.app.push_screen(TagsScreen(" ".join(tags)), self._tagged)

    def _tagged(self, typed: str | None) -> None:
        if typed is not None and self.draft:
            tags = clean_tags(re.split(r"[\s,]+", typed), self.reader.known_tags())
            self.set_assist(replace(self.draft.assist or Assist("", (), ""), tags=tags))


class TagsScreen(ModalScreen[str | None]):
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
