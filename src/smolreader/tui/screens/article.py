import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from rich.cells import cell_len, set_cell_size
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Static

from smolreader import labels
from smolreader.api import Reader
from smolreader.lists import Entry
from smolreader.model import NoArticle
from smolreader.prose import Prose, plain, to_prose
from smolreader.store.drafts import Draft
from smolreader.tui.screens.base import ArticleKeys
from smolreader.tui.theme import colors
from smolreader.tui.widgets.article import ArticleView
from smolreader.tui.widgets.smol import FRAME_S, Mood, bar_face

WORDS_PER_MINUTE = 230
CHEER_S = 3
KEYS = "Esc: back  s: save  d: discuss  o: browser  l: later  ?: help"
NOTE_BAR = "▌ "


@dataclass(frozen=True)
class Page:
    draft: Draft
    proses: Sequence[Prose]


def page_of(draft: Draft) -> Page:
    """The summary, the article with each inline note under its paragraph, and the tags."""
    article, assist = draft.article, draft.assist
    parts: list[Prose] = []
    if assist and assist.summary:
        parts += [plain("label", "Summary"), plain("paragraph", assist.summary), plain("label", "Article")]
    for prose in to_prose(article.markdown, article.url):
        if not prose.lines and prose.kind != "rule":
            continue
        parts.append(prose)
        parts += [plain("note", h.note, NOTE_BAR) for h in draft.highlights if h.block == prose.number and h.note]
    if assist and assist.tags:
        parts.append(plain("tags", " ".join(f"#{tag}" for tag in assist.tags)))
    return Page(draft, parts)


class ArticleScreen(ArticleKeys):
    CSS = """
    #body { padding: 1 0; }
    #message { width: 1fr; padding: 0 3; display: none; }
    #notes {
        width: 24; padding: 0 1; border-left: solid $panel; display: none; scrollbar-size-vertical: 1;
        scrollbar-color: $panel; scrollbar-background: $background;
    }
    #notes > Static { height: auto; }
    #face { width: 8; }
    #footer { height: 1; padding: 0 1; }
    #keys { width: 1fr; }
    """
    BINDINGS = [Binding("escape,q", "back"), Binding("s", "save")]

    def __init__(self, reader: Reader, entry: Entry) -> None:
        super().__init__(reader)
        self._entry = entry
        self.cancel = threading.Event()
        self.page: Page | None = None
        self.mood: Mood = "looking_up"
        self.tick = 0
        self.face = ""

    @property
    def entry(self) -> Entry:
        return self._entry

    def compose(self) -> ComposeResult:
        yield Static(classes="bar", id="title")
        with Horizontal(id="body"):
            yield Static("Loading", id="message")
            yield ArticleView()
            with VerticalScroll(id="notes", can_focus=False):
                yield Static()
        with Horizontal(id="footer"):
            yield Static(id="face")
            yield Static(Text(KEYS, colors.muted), id="keys")

    def on_mount(self) -> None:
        self.query_one("#message").display = True
        self.query_one(ArticleView).focus()
        self._draw_title()
        self._advance()
        self.set_interval(FRAME_S, self._advance)
        self.main.in_background(self._read, self._show)

    def on_unmount(self) -> None:
        """You can also quit."""
        self.cancel.set()

    def on_resize(self) -> None:
        self._draw_title()

    def _read(self) -> Page | NoArticle:
        found = self.reader.open(self._entry, self.cancel)
        if isinstance(found, NoArticle):
            return found
        draft = self.reader.drafts.load(found.key)
        return page_of(draft or Draft(found))

    def _show(self, result: Page | NoArticle) -> None:
        if self.cancel.is_set():
            return
        self.mood = "reading"
        message = self.query_one("#message", Static)
        if isinstance(result, NoArticle):
            message.update(f"{labels.NO_ARTICLE[result.reason]}\n\no: browser")
            return
        self.page = result
        self.mark_opened(self._entry)
        message.display = False
        self.query_one(ArticleView).show(result.proses, result.draft.highlights)
        self._draw_title()
        self._draw_notes(result.draft)

    def _draw_title(self) -> None:
        title, rest = self._entry.title, urlsplit(self._entry.url).hostname or ""
        if self.page:
            article = self.page.draft.article
            title, rest = article.title, urlsplit(article.url).hostname or ""
            rest += f", {max(1, round(article.words / WORDS_PER_MINUTE))} min"
        room = self.size.width - 2 - 3 - cell_len(rest)
        if cell_len(title) > room:
            title = set_cell_size(title, max(0, room - 1)).rstrip() + "…"
        text = Text(title, f"bold {colors.muted}", no_wrap=True)
        text.append(f"   {rest}", f"not bold {colors.dim}")
        self.query_one("#title", Static).update(text)

    def _draw_notes(self, draft: Draft) -> None:
        text = Text(style=colors.foreground)
        if draft.note.strip():
            text.append("Note\n", f"bold {colors.bookmark}").append(f"{draft.note.strip()}\n\n")
        if draft.highlights:
            text.append(f"Highlights {len(draft.highlights)}\n", f"bold {colors.bookmark}")
            ordered = sorted(draft.highlights, key=lambda highlight: (highlight.block, highlight.start))
            text.append("\n\n".join(highlight.quote for highlight in ordered))
        self.query_one("#notes > Static", Static).update(text)
        self.query_one("#notes").display = bool(text)

    def _advance(self) -> None:
        face = bar_face(self.mood, self.tick)
        self.tick += 1
        if (key := f"{face.plain}{face.style}") != self.face:
            self.face = key
            self.query_one("#face", Static).update(face)

    def _set_mood(self, mood: Mood) -> None:
        self.mood, self.tick = mood, 0

    def action_back(self) -> None:
        self.cancel.set()
        self.dismiss()

    def action_save(self) -> None:
        if self.page:
            self.main.save(self._entry, self._saved)

    def _saved(self, result: Path | str) -> None:
        if isinstance(result, Path) and self.is_attached:
            self._set_mood("done")
            self.set_timer(CHEER_S, lambda: self._set_mood("reading"))
