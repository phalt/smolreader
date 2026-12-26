import re
from dataclasses import replace

from textual.binding import Binding

from smolreader import labels
from smolreader.api import ConfigError
from smolreader.assist import AssistCall, Assisted, AssistFailed, clean_tags, with_tags_of
from smolreader.model import Assist
from smolreader.tui.screens.line import LineScreen
from smolreader.tui.screens.open import OpenArticle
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
            self.app.push_screen(LineScreen("Tags", " ".join(tags), self._tagged))

    def _tagged(self, typed: str) -> None:
        if self.draft:
            tags = clean_tags(re.split(r"[\s,]+", typed), self.reader.known_tags())
            self.set_assist(replace(self.draft.assist or Assist("", (), ""), tags=tags))
