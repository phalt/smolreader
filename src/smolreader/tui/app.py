import os
import sys
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path

from textual.app import App
from textual.binding import Binding

from smolreader import labels
from smolreader.api import Cancelled, ConfigError, Reader
from smolreader.model import NoArticle
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.theme import use_theme
from smolreader.tui.widgets.smol import use_mascot


class Failure(str):
    """A short text for you to read."""


class ReaderApp(App[None]):
    TITLE = "smolreader"
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [Binding("ctrl+q", "quit", "Quit", priority=True)]
    CSS = """
    Screen { background: $background; color: $foreground; }
    .bar { height: 1; padding: 0 1; }
    """

    def __init__(self, reader: Reader) -> None:
        super().__init__()
        self.reader = reader
        self.writing = threading.Lock()
        """Held while a save writes, so that you cannot quit in the middle of one."""
        self.closing = threading.Event()
        self.appearance = reader.appearance()
        use_theme(self, self.appearance.theme, self.appearance.themes)
        use_mascot(self.appearance.mascot)

    def on_mount(self) -> None:
        self.push_screen(ListScreen(self.reader))
        if self.appearance.error:
            self.call_after_refresh(self.say, self.appearance.error, True)

    def in_background[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Calls `done` in the app when `work` ends. The thread is a daemon, because a slow site must not stop you
        when you quit. A Textual worker does that.
        """

        def run() -> None:
            try:
                result = work()
            except Cancelled:
                return
            except Exception as error:
                self.call_later(_raise, error)
            else:
                self.call_later(done, result)

        threading.Thread(target=run, daemon=True).start()

    def say(self, message: str, error: bool = False) -> None:
        self.notify(message, severity="error" if error else "information", timeout=8 if error else 3, markup=False)

    def browse(self, url: str) -> None:
        self.in_background(
            lambda: webbrowser.open(url), lambda opened: None if opened else self.say("No browser", error=True)
        )

    def save(self, url: str, done: Callable[[Path | Failure], None]) -> None:
        """Gets the article first when there is no draft."""

        def work() -> Path | Failure:
            found = self.reader.read(url, self.closing)
            if isinstance(found, NoArticle):
                return Failure(labels.NO_ARTICLE[found.reason])
            with self.writing:
                try:
                    return self.reader.save(found.key)
                except (ConfigError, OSError) as error:
                    return Failure(error)

        def saved(result: Path | Failure) -> None:
            if isinstance(result, Failure):
                self.say(result, error=True)
            else:
                self.say(f"Saved: {result.name}")
            done(result)

        self.in_background(work, saved)


def _raise(error: Exception) -> None:
    raise error


def run(reader: Reader) -> None:
    app = ReaderApp(reader)
    app.run()
    app.closing.set()
    app.writing.acquire()
    # A request to a slow site can still run in a thread. Python waits for it, but you do not have to: every file is
    # safe when the app stops at any moment.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(app.return_code or 0)
