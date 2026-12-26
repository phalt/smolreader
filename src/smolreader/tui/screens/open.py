"""An article that is open. It has one request at a time: for a summary, or for its page."""

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from smolreader.api import Reader
from smolreader.assist import AssistCall
from smolreader.model import Article
from smolreader.prose import Prose
from smolreader.store.drafts import Draft
from smolreader.tui.page import Page
from smolreader.tui.screens.base import ArticleKeys


@dataclass(frozen=True)
class NewText:
    article: Article
    proses: Sequence[Prose]


class Refetch:
    """The app gets the page again."""

    def __init__(self) -> None:
        self.stopped = threading.Event()

    def cancel(self) -> None:
        self.stopped.set()


@dataclass(frozen=True)
class Doubtful:
    """A new text that can be wrong. It waits for a second `R`."""

    new: NewText
    why: str


Request = AssistCall | Refetch | Doubtful


class OpenArticle(ArticleKeys):
    def __init__(self, reader: Reader) -> None:
        super().__init__(reader)
        self.page: Page | None = None
        self.request: Request | None = None

    @property
    def draft(self) -> Draft | None:
        return self.page.draft if self.page else None

    def show_page(self) -> None:
        raise NotImplementedError

    def request_changed(self) -> None:
        raise NotImplementedError

    def on_unmount(self) -> None:
        self._cancel()

    def store(self, draft: Draft, write: Callable[[], None]) -> None:
        if self.page:
            self.page = replace(self.page, draft=draft)
            try:
                write()
            except OSError as error:
                self.main.say(f"Not stored: {error}", error=True)

    @property
    def request_mode(self) -> str | None:
        """The keys that the footer shows for the request."""
        match self.request:
            case AssistCall():
                return "summarising"
            case Refetch():
                return "fetching"
            case Doubtful():
                return "doubtful"
        return None

    def start_request[T](self, request: AssistCall | Refetch, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Calls `done` with the result, but not after you stopped the request or while the app quits."""

        def ended(result: T) -> None:
            if self.request is request and self.main.is_running:
                self.set_request(None)
                done(result)

        self.set_request(request)
        self.main.in_background(work, ended)

    def stop_request(self) -> None:
        self._cancel()
        self.request_changed()

    def set_request(self, request: Request | None) -> None:
        self.request = request
        self.request_changed()

    def _cancel(self) -> None:
        if isinstance(self.request, AssistCall | Refetch):
            self.request.cancel()
        self.request = None
