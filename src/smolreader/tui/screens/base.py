"""The keys that work in the list and in an article."""

import os
import shlex
import subprocess
from typing import TYPE_CHECKING, cast

from textual.binding import Binding
from textual.screen import Screen

from smolreader.api import Reader
from smolreader.lists import Entry
from smolreader.tui.screens.help import HelpScreen

if TYPE_CHECKING:
    from smolreader.tui.app import ReaderApp


class ArticleKeys(Screen[None]):
    BINDINGS = [
        Binding("d", "discuss"),
        Binding("o", "browse"),
        Binding("e", "edit"),
        Binding("l", "later"),
        Binding("question_mark", "help"),
    ]

    def __init__(self, reader: Reader) -> None:
        super().__init__()
        self.reader = reader

    @property
    def main(self) -> ReaderApp:
        return cast("ReaderApp", self.app)

    @property
    def entry(self) -> Entry | None:
        """The article that a key acts on."""
        raise NotImplementedError

    def changed(self) -> None:
        """You marked the article."""

    def mark_opened(self, entry: Entry) -> None:
        if not entry.opened:
            self.reader.events.mark("opened", entry.key, True, self.reader.now())
            self.changed()

    def action_discuss(self) -> None:
        if entry := self.entry:
            if entry.discussion_url:
                self.main.browse(entry.discussion_url)
            else:
                self.main.say("No discussion")

    def action_browse(self) -> None:
        if entry := self.entry:
            self.main.browse(entry.url)
            self.mark_opened(entry)

    def action_later(self) -> None:
        if entry := self.entry:
            marks = self.reader.events.read()
            later = marks.main_key(entry.key) not in marks.later
            self.reader.events.mark("later", entry.key, later, self.reader.now())
            self.main.say("Added to Later" if later else "Removed from Later")
            self.changed()

    def action_edit(self) -> None:
        if not (entry := self.entry):
            return
        path = self.reader.saved_path(entry)
        try:
            editor = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "")
        except ValueError:
            editor = []
        if path is None:
            self.main.say("Not saved")
        elif not path.is_file():
            self.main.say(f"No file: {path}", error=True)
        elif not editor:
            self.main.say("Set $EDITOR", error=True)
        else:
            try:
                with self.app.suspend():
                    subprocess.run([*editor, str(path)], check=False)
            except OSError as error:
                self.main.say(str(error), error=True)

    def action_help(self) -> None:
        self.app.push_screen(HelpScreen())
