import os
import sys
import threading
import time
import webbrowser
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from textual.app import App
from textual.binding import Binding

from smolreader import labels
from smolreader.api import Cancelled, ConfigError, Reader, SitesError
from smolreader.lists import Entry
from smolreader.model import NoArticle
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.theme import use_theme
from smolreader.tui.widgets.smol import use_mascot

SAVE_WAIT_S = 30
CHILD_STOP_S = 0.1
"""`extract.py` stops the process that reads a page in this time after a cancel."""


class Failure(str):
    """A short text for you to read."""


@dataclass
class SaveJob:
    title: str
    thread: threading.Thread | None = None
    result: Path | Failure | None = None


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
        self.jobs: list[SaveJob] = []
        """The saves that did not end yet. They end after you quit."""
        self.appearance = reader.appearance()
        use_theme(self, self.appearance.theme, self.appearance.themes)
        use_mascot(self.appearance.mascot)

    def on_mount(self) -> None:
        with suppress(OSError):
            self.reader.remove_old_drafts()
        self.push_screen(ListScreen(self.reader))
        if self.appearance.error:
            self.call_after_refresh(self.say, self.appearance.error, True)

    def in_background[T](self, work: Callable[[], T], done: Callable[[T], None]) -> threading.Thread:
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

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        return thread

    def say(self, message: str, error: bool = False) -> None:
        self.notify(message, severity="error" if error else "information", timeout=8 if error else 3, markup=False)

    def browse(self, url: str) -> None:
        self.in_background(
            lambda: webbrowser.open(url), lambda opened: None if opened else self.say("No browser", error=True)
        )

    def save(self, entry: Entry, done: Callable[[Path | Failure], None]) -> None:
        """Gets the article first when there is no draft."""

        def work() -> Path | Failure:
            job.result = self._write(entry)
            return job.result

        def saved(result: Path | Failure) -> None:
            self.jobs.remove(job)
            if isinstance(result, Failure):
                self.say(result, error=True)
            else:
                self.say(f"Saved: {result.name}")
            done(result)

        job = SaveJob(entry.title)
        self.jobs.append(job)
        job.thread = self.in_background(work, saved)

    def _write(self, entry: Entry) -> Path | Failure:
        found = self.reader.open(entry)
        if isinstance(found, NoArticle):
            return Failure(labels.NO_ARTICLE[found.reason])
        try:
            return self.reader.save(found.key)
        except (ConfigError, OSError) as error:
            return Failure(error)


def _raise(error: Exception) -> None:
    raise error


def start() -> None:
    try:
        app = ReaderApp(Reader())
    except SitesError as error:
        sys.exit(str(error))
    app.run()
    code = app.return_code or 0
    for job in app.jobs:
        if job.thread and not job.result:
            print(f"Saving: {job.title}", flush=True)
            with suppress(KeyboardInterrupt):
                job.thread.join(SAVE_WAIT_S)
        if not isinstance(job.result, Path):
            print(f"Not saved: {job.title}", file=sys.stderr)
            code = 1
    time.sleep(CHILD_STOP_S)
    # A request to a slow site can still run in a thread. Python waits for it, but you do not have to: every file is
    # safe when the app stops at any moment.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
