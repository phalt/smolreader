"""Type an address, see the articles of its feed, and add it."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, cast

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Input, Static

from smolreader.adding import Found, NotFound
from smolreader.api import Reader, SitesError
from smolreader.config.sites import MAX_TAG
from smolreader.model import Site
from smolreader.tui.theme import colors

if TYPE_CHECKING:
    from smolreader.tui.app import ReaderApp


@dataclass(frozen=True)
class Typing:
    pass


@dataclass(frozen=True)
class Choosing:
    """The feeds of the page in order, with `found` on the screen. An address in `after` is a feed that nobody asked for
    yet.
    """

    found: Found
    before: tuple[Found, ...] = ()
    after: tuple[Found | str, ...] = ()

    @property
    def count(self) -> str:
        total = len(self.before) + 1 + len(self.after)
        return f"{len(self.before) + 1} of {total}" if total > 1 else ""

    def then(self, found: Found) -> Choosing:
        """`found` is the first one in `after`."""
        return Choosing(found, (*self.before, self.found), self.after[1:])

    def from_start(self) -> Choosing:
        first, *rest = (*self.before, self.found)
        return Choosing(first, (), tuple(rest))


@dataclass(frozen=True)
class Looking:
    """`choice` is what the screen shows until the next feed is here."""

    choice: Choosing | None = None


@dataclass(frozen=True)
class Adding:
    choice: Choosing


State = Typing | Looking | NotFound | Choosing | Adding


class AddScreen(Screen[Site]):
    """Gives the new site, or None when you cancel."""

    CSS = """
    AddScreen Horizontal { height: 1; margin: 0 1; max-width: 78; }
    AddScreen Input { width: 1fr; height: 1; border: none; padding: 0 1; background: $panel; }
    AddScreen #url-row { margin: 1 1 0 1; }
    AddScreen .label { width: 6; color: $text-muted; }
    AddScreen #tag-label { margin-left: 2; width: 5; }
    AddScreen #tag { width: 6; }
    AddScreen #feed { width: 1fr; padding: 0 1; }
    AddScreen #count { width: auto; }
    AddScreen #articles { height: 1fr; margin: 1; }
    AddScreen #feed, AddScreen #articles { text-wrap: nowrap; text-overflow: ellipsis; }
    AddScreen .found { display: none; }
    AddScreen.choosing .found { display: block; }
    """
    BINDINGS = [
        Binding("escape", "cancel"),
        Binding("tab", "next_feed"),
        Binding("down", "app.focus_next"),
        Binding("up", "app.focus_previous"),
    ]

    def __init__(self, reader: Reader) -> None:
        super().__init__()
        self.reader = reader
        self.state: State = Typing()

    @property
    def main(self) -> ReaderApp:
        return cast("ReaderApp", self.app)

    def compose(self) -> ComposeResult:
        title = Text("smolreader   ", f"bold {colors.accent}").append("Add site", f"not bold {colors.dim}")
        yield Static(title, classes="bar", id="title")
        with Horizontal(id="url-row"):
            yield Static("URL", classes="label")
            yield Input(id="url")
        with Horizontal(classes="found"):
            yield Static("Name", classes="label")
            yield Input(id="name")
            yield Static("Tag", classes="label", id="tag-label")
            yield Input(id="tag", max_length=MAX_TAG)
        with Horizontal(classes="found"):
            yield Static("Feed", classes="label")
            yield Static(id="feed")
            yield Static(id="count")
        yield Static(id="articles")
        yield Static(classes="bar", id="keys")

    def on_mount(self) -> None:
        self.url, self.site_name, self.tag = (self.query_one(f"#{name}", Input) for name in ("url", "name", "tag"))
        self.url.focus()
        self._show(Typing())

    def _show(self, state: State) -> None:
        self.state = state
        choice = state if isinstance(state, Choosing) else state.choice if isinstance(state, Looking | Adding) else None
        self.set_class(choice is not None, "choosing")
        if choice:
            self.query_one("#feed", Static).update(Text(choice.found.site.url, colors.foreground))
            self.query_one("#count", Static).update(Text(choice.count, colors.dim))
        self.query_one("#articles", Static).update(self._articles())
        self._draw_keys()

    def _articles(self) -> Text:
        match self.state:
            case Typing():
                return Text()
            case Looking():
                return Text("Loading", colors.dim)
            case NotFound(message):
                return Text(message, colors.rec)
            case Choosing(found) | Adding(Choosing(found)):
                return Text("\n".join(found.titles) or "No articles", colors.foreground if found.titles else colors.dim)

    def _draw_keys(self) -> None:
        self.query_one("#keys", Static).update(Text("  ".join(self._keys()), colors.muted))

    def _keys(self) -> Iterable[str]:
        match self.state:
            case Typing() | NotFound():
                yield "Enter: find"
            case Choosing(before=before, after=after):
                if not self.url.has_focus:
                    yield "Enter: add"
                if before or after:
                    yield "Tab: next feed"
        if not isinstance(self.state, Adding):
            yield "Esc: cancel"

    def on_descendant_focus(self) -> None:
        self._draw_keys()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input is self.url and not isinstance(self.state, Typing | Adding):
            self._show(Typing())

    def on_input_submitted(self, event: Input.Submitted) -> None:
        match self.state:
            case Typing() | NotFound():
                self._look(self.url.value)
            case Choosing() as choice if event.input is self.url:
                self._edit(choice)
            case Choosing() as choice:
                self._add(choice)

    def action_next_feed(self) -> None:
        match self.state:
            case Choosing(after=(str(address), *_)) as choice:
                self._look(address, choice)
            case Choosing(after=(Found() as found, *_)) as choice:
                self._edit(choice.then(found))
            case Choosing(before=(_, *_)) as choice:
                self._edit(choice.from_start())

    def _look(self, address: str, choice: Choosing | None = None) -> None:
        looking = Looking(choice)

        def done(result: Found | NotFound) -> None:
            if self.state is not looking:
                return
            match result:
                case Found() as found:
                    self._edit(choice.then(found) if choice else Choosing(found, after=found.others))
                case NotFound(message) if choice:
                    self._show(replace(choice, after=choice.after[1:]))
                    self.main.say(f"{message}: {address}", error=True)
                case missing:
                    self._show(missing)

        self._show(looking)
        self.main.in_background(lambda: self.reader.discover(address), done)

    def _edit(self, choice: Choosing) -> None:
        self._show(choice)
        self.site_name.value, self.tag.value = choice.found.site.name, choice.found.site.tag
        self.site_name.focus()
        self.site_name.select_all()

    def _add(self, choice: Choosing) -> None:
        name, tag = self.site_name.value, self.tag.value

        def work() -> Site | SitesError:
            try:
                return self.reader.add(choice.found, name, tag)
            except SitesError as error:
                return error

        def done(result: Site | SitesError) -> None:
            if isinstance(result, Site):
                self.dismiss(result)
            else:
                self._show(choice)
                self.main.say(str(result), error=True)

        self._show(Adding(choice))
        self.main.in_background(work, done)

    def action_cancel(self) -> None:
        if not isinstance(self.state, Adding):
            self.state = Typing()
            self.dismiss(None)
