from datetime import datetime
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import ScreenResume
from textual.widgets import Input, Static

from smolreader import labels
from smolreader.api import Reader
from smolreader.lists import ALL, Entry, Listing, Place
from smolreader.model import Site
from smolreader.tui.screens.add import AddScreen
from smolreader.tui.screens.article import ArticleScreen
from smolreader.tui.screens.base import ArticleKeys
from smolreader.tui.screens.settings import open_settings
from smolreader.tui.theme import colors
from smolreader.tui.widgets.lists import Articles, Sidebar
from smolreader.tui.widgets.picker import Picker
from smolreader.tui.widgets.smol import CHEER_S, Mood, Smol

KEYS = "Enter: read  s: save  d: discuss  x: hide  l: later  a: add  /: find  ?: help"
SITE_KEYS = "Enter: articles  r: refresh  a: add site  c: settings  ?: help  q: quit"
SAVED_KEYS = "Enter: read  s: save  e: edit file  d: discuss  /: find  ?: help"


class ListScreen(ArticleKeys):
    CSS = """
    #side { width: 18; padding: 1 0 0 1; border-right: solid $panel; }
    #places { height: auto; max-height: 1fr; margin-bottom: 1; }
    #main { width: 1fr; padding: 1 0 0 1; }
    #articles { height: 1fr; }
    #find { display: none; border: none; height: 1; padding: 0 1; background: $panel; }
    ListScreen.finding #find { display: block; }
    ListScreen.finding #keys { display: none; }
    """
    BINDINGS = [
        Binding("s", "save"),
        Binding("x", "hide"),
        Binding("r", "refresh"),
        Binding("a", "add"),
        Binding("c", "settings"),
        Binding("slash", "find"),
        Binding("escape", "clear"),
        Binding("left", "side"),
        Binding("right", "articles"),
        Binding("q", "app.quit"),
    ]

    def __init__(self, reader: Reader) -> None:
        super().__init__(reader)
        self.listing = Listing(())
        self.filter = ""
        self.shown: Place | None = None
        self.loading_list = self.load_again = False
        self.refreshing = self.nothing_new = self.cheering = False
        self.saving = 0
        self.touched = False
        """Whether you moved the cursor or opened an article."""

    def compose(self) -> ComposeResult:
        yield Static(classes="bar", id="title")
        with Horizontal():
            with Vertical(id="side"):
                yield Sidebar()
                yield Smol()
            with Vertical(id="main"):
                yield Articles(self.reader.now())
        yield Input(placeholder="Find a title", id="find")
        yield Static(KEYS, classes="bar", id="keys")

    def on_mount(self) -> None:
        self.sidebar, self.articles = self.query_one(Sidebar), self.query_one(Articles)
        self.smol = self.query_one(Smol)
        self._show_places()
        self.articles.focus()
        self._load()
        self._refresh()

    def _show_places(self) -> None:
        places = self.reader.places()
        self.sidebar.show([*places[:4], None, *places[4:]], self.sidebar.cursor)

    def on_resize(self) -> None:
        self.call_after_refresh(self._fit_smol)

    def on_screen_resume(self, _: ScreenResume) -> None:
        """You can change the draft and the marks in the reader, and Smol in the settings."""
        self._load()
        self.smol.redraw()
        self._fit_smol()

    def _fit_smol(self) -> None:
        """Smol hides when the sites need its rows."""
        room = self.size.height - 3 - len(self.sidebar.items) - 1
        self.smol.display = self.smol.styles.height is None or self.smol.styles.height.value <= room

    # The list

    @property
    def place(self) -> Place:
        return self.sidebar.current or ALL

    @property
    def entry(self) -> Entry | None:
        """None while the list of another place shows, and while the cursor is in the sidebar."""
        return self.articles.current if self.shown == self.place and not self.sidebar.has_focus else None

    def changed(self) -> None:
        self._load()

    def _load(self) -> None:
        """One load at a time. A second one starts after it when something changed in the meantime."""
        if self.loading_list:
            self.load_again = True
            return
        self.loading_list, self.load_again = True, False
        place = self.place
        self.main.in_background(lambda: self.reader.listing(place), lambda listing: self._loaded(place, listing))

    def _loaded(self, place: Place, listing: Listing) -> None:
        self.loading_list = False
        if self.load_again:
            self._load()
        if place != self.place:
            return
        same_place, self.shown = place == self.shown, place
        self.listing = listing
        self.sidebar.failed = listing.errors
        self.sidebar.refresh()
        self._draw(keep_cursor=same_place)

    def _draw(self, keep_cursor: bool = True) -> None:
        """The cursor stays on its article. When that one leaves, the cursor goes to the next one. After the start, it
        stays at the top until you move it, so that you see the new articles.
        """
        entries = [entry for entry in self.listing.entries if self.filter.casefold() in entry.title.casefold()]
        before, cursor = self.articles.current, self.articles.cursor
        if not keep_cursor:
            cursor = 0
        elif before and self.touched:
            rows = [(entry.key, entry.draft) for entry in entries]
            row = before.key, before.draft
            cursor = rows.index(row) if row in rows else cursor
        self.articles.now = self.reader.now()
        self.articles.empty = "" if self.shown is None else "No sites" if not self.reader.sites else "No articles"
        self.articles.show(entries, cursor)
        self._draw_title()

    def _draw_title(self) -> None:
        found, total = len(self.articles.items), len(self.listing.entries)
        count = f"{found} of {total}" if self.filter else f"{total}"
        parts = [self.place.name, f"{count} article{'' if total == 1 else 's'}"]
        if self.refreshing:
            parts.append("updating")
        elif self.listing.updated:
            parts.append(f"updated {_clock(self.listing.updated, self.reader.now())}")
        text = Text("smolreader   ", f"bold {colors.accent}")
        text.append(", ".join(parts), f"not bold {colors.dim}")
        if error := self.listing.errors.get(self.place.site_id):
            text.append(f"   {error}", f"not bold {colors.rec}")
        text.no_wrap = True
        self.query_one("#title", Static).update(text)
        self._draw_keys()

    def _draw_keys(self) -> None:
        saved = SAVED_KEYS if self.place.kind == "saved" else KEYS
        self.query_one("#keys", Static).update(Text(SITE_KEYS if self.sidebar.has_focus else saved, colors.muted))

    def on_descendant_focus(self) -> None:
        self._draw_keys()

    def on_picker_moved(self, event: Picker.Moved) -> None:
        if event.picker is self.sidebar:
            self._empty_find()
            self._load()
        else:
            self.touched = True

    def on_picker_chosen(self, event: Picker.Chosen) -> None:
        self.touched = True
        if self.app.screen is not self:
            return  # The second Enter of two fast ones.
        if event.picker is self.sidebar:
            self.articles.focus()
        elif entry := self.entry:
            self.app.push_screen(ArticleScreen(self.reader, entry))

    def action_side(self) -> None:
        self.sidebar.focus()

    def action_articles(self) -> None:
        self.articles.focus()

    def action_hide(self) -> None:
        self.touched = True
        if (entry := self.entry) and self.place.kind not in ("notes", "saved"):
            self.reader.events.mark("hidden", entry.key, True, self.reader.now())
            self._load()

    # Find

    def action_find(self) -> None:
        self.touched = True
        self.add_class("finding")
        self.query_one(Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        self.filter = event.value.strip()
        self._draw(keep_cursor=False)

    def on_input_submitted(self) -> None:
        self.remove_class("finding")
        self.articles.focus()

    def action_clear(self) -> None:
        self._empty_find()
        self.on_input_submitted()
        self._draw()

    def _empty_find(self) -> None:
        self.filter = ""
        with self.prevent(Input.Changed):
            self.query_one(Input).value = ""

    # Settings and sites

    def action_settings(self) -> None:
        open_settings(self.main)

    def action_add(self) -> None:
        self.app.push_screen(AddScreen(self.reader), self._added)

    def _added(self, site: Site | None) -> None:
        if site:
            self._show_places()
            self._fit_smol()
            self.sidebar.go_to(len(self.sidebar.items) - 1)

    # Refresh and save

    def action_refresh(self) -> None:
        self._refresh(asked=True)

    def _refresh(self, asked: bool = False) -> None:
        if self.refreshing:
            return
        self.refreshing = True
        self._set_mood()
        self._draw_title()

        def one(_: Site) -> None:
            self.app.call_later(self._load)

        def work() -> tuple[int, set[str]]:
            before = {story.key for story in self.reader.all_stories()}
            number = self.reader.refresh(one)
            return number, {story.key for story in self.reader.all_stories()} - before

        def done(result: tuple[int, set[str]]) -> None:
            number, new = result
            self.refreshing = False
            self.nothing_new = bool(number) and not new
            self._set_mood()
            self._load()
            if asked and not number:
                self.main.say("Updated less than 10 min ago")

        self.main.in_background(work, done)

    def action_save(self) -> None:
        if entry := self.entry:
            self.saving += 1
            self._set_mood()
            self.main.save(entry, self._saved)

    def _saved(self, result: Path | str) -> None:
        self.saving -= 1
        self.cheering = isinstance(result, Path)
        self._set_mood()
        self.set_timer(CHEER_S, self._calm)
        self._load()

    def _calm(self) -> None:
        self.cheering = False
        self._set_mood()

    def _set_mood(self) -> None:
        mood: Mood = "reading"
        if self.refreshing or self.saving:
            mood = "looking_up"
        elif self.cheering:
            mood = "done"
        elif self.nothing_new:
            mood = "sleeping"
        self.smol.mood = mood


def _clock(then: datetime, now: datetime) -> str:
    then, now = then.astimezone(), now.astimezone()
    return f"{then:%H:%M}" if then.date() == now.date() else labels.day(then)
