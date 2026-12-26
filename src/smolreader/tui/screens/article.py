import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from rich.cells import cell_len, set_cell_size
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.timer import Timer
from textual.widgets import Static

from smolreader import labels
from smolreader.api import Reader
from smolreader.highlights import Range, around, touched, with_note, with_parts, without
from smolreader.lists import Entry
from smolreader.model import Highlight, NoArticle
from smolreader.store.drafts import Draft
from smolreader.tui.page import Page, page_of
from smolreader.tui.screens.base import ArticleKeys
from smolreader.tui.screens.confirm import ConfirmScreen
from smolreader.tui.theme import colors
from smolreader.tui.widgets.notes import NotesPanel
from smolreader.tui.widgets.reading import Cursor, ReadingView
from smolreader.tui.widgets.smol import FRAME_S, Mood, bar_face

WORDS_PER_MINUTE = 230
CHEER_S = 3
KEEP_AFTER_S = 0.3
WIDE = 100
"""From this width, the box for a note goes beside the article. Below it, the box has the lower half."""
KEYS = {
    "reading": "Esc: back  v: highlight  n: note  s: save  d: discuss  ?: help",
    "cursor": "j k: sentence  {h}  i: inline note  v: select  Esc: done",
    "selecting": "w b: word  {h}  i: inline note  Esc: cancel",
    "mouse": "{h}  i: inline note  Esc: cancel",
    "beside": "Esc: close note  Tab: write  v: highlight  s: save",
    "writing": "Esc: done  Tab: article",
}


class ArticleScreen(ArticleKeys):
    CSS = """
    #body { padding: 1 0; }
    #message { width: 1fr; padding: 0 3; display: none; }
    #body.half { layout: vertical; }
    #body.half NotesPanel { width: 100%; height: 50%; border-left: none; border-top: solid $panel; padding: 0 3; }
    #face { width: 8; }
    #footer { height: 1; padding: 0 1; }
    #keys { width: 1fr; }
    """
    BINDINGS = [
        Binding("escape", "escape", priority=True),  # Textual ends a mouse selection before other keys.
        Binding("q", "back"),
        Binding("s", "save"),
        Binding("h", "highlight"),
        Binding("i", "inline_note"),
        Binding("n", "note"),
    ]

    def __init__(self, reader: Reader, entry: Entry) -> None:
        super().__init__(reader)
        self._entry = entry
        self.cancel = threading.Event()
        self.page: Page | None = None
        self.mood: Mood = "looking_up"
        self.tick = 0
        self.face = ""
        self.writing_on: str | None = None
        """The ID of the highlight whose note is in the box, or None for the general note."""
        self.unkept: Timer | None = None

    @property
    def entry(self) -> Entry:
        return self._entry

    def compose(self) -> ComposeResult:
        yield Static(classes="bar", id="title")
        with Horizontal(id="body"):
            yield Static("Loading", id="message")
            yield ReadingView()
            yield NotesPanel()
        with Horizontal(id="footer"):
            yield Static(id="face")
            yield Static(id="keys")

    def on_mount(self) -> None:
        self.query_one("#message").display = True
        self.view, self.notes = self.query_one(ReadingView), self.query_one(NotesPanel)
        self.view.focus()
        self._draw_keys()
        self._draw_title()
        self._advance()
        self.set_interval(FRAME_S, self._advance)
        self.main.in_background(self._read, self._show)

    def on_unmount(self) -> None:
        """You can also quit."""
        self.cancel.set()
        self._keep_note()

    def on_resize(self) -> None:
        self._draw_title()
        self._place_notes()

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
        self._show_page()
        self._draw_title()

    def _show_page(self) -> None:
        if self.page:
            self.view.show(self.page.proses(), self.page.draft.highlights)
            self.notes.show(self.page.draft)
            self._draw_keys()

    def _place_notes(self) -> None:
        wide = self.size.width >= WIDE
        self.notes.set_class(wide, "wide")
        self.query_one("#body").set_class(self.notes.writing and not wide, "half")

    def _draw_keys(self) -> None:
        mode = self.view.mode
        if self.notes.writing:
            mode = "writing" if self.notes.focused else "beside" if mode == "reading" else mode
        h = "h: remove" if self._chosen() else "h: highlight"
        self.query_one("#keys", Static).update(Text(KEYS[mode].format(h=h), colors.muted, no_wrap=True))

    def on_reading_view_changed(self) -> None:
        self._draw_keys()

    def on_descendant_focus(self) -> None:
        self._draw_keys()

    def _store(self, draft: Draft, write: Callable[[], None]) -> None:
        if self.page:
            self.page = replace(self.page, draft=draft)
            try:
                write()
            except OSError as error:
                self.main.say(f"Not stored: {error}", error=True)

    # Highlights

    def _chosen(self) -> list[Highlight]:
        """The highlights that `h` removes: the ones under the cursor, or the ones that a selection is inside of."""
        if not self.page:
            return []
        highlights, parts = self.page.draft.highlights, self.view.parts()
        if self.view.mode == "cursor":
            return [highlight for part in parts for highlight in touched(highlights, part)]
        found = [around(highlights, part) for part in parts]
        return [highlight for highlight in found if highlight] if all(found) else []

    def _set_highlights(self, highlights: tuple[Highlight, ...]) -> None:
        if self.page:
            draft = replace(self.page.draft, highlights=highlights)
            self._store(draft, lambda: self.reader.drafts.save_highlights(draft.article.key, highlights))

    def action_highlight(self) -> None:
        if not self.page:
            return
        if self.notes.writing and self.writing_on:
            self._close_note()  # The highlight of that note can go now.
        chosen = self._chosen()
        if any(highlight.note for highlight in chosen):
            self.app.push_screen(
                ConfirmScreen("Remove the highlight and its note?", "remove"),
                lambda yes: self._remove(chosen) if yes else None,
            )
        elif chosen:
            self._remove(chosen)
        elif parts := self.view.parts():
            self._mark(parts)
            self._end_selection()
        else:
            self.view.show_cursor()

    def _mark(self, parts: list[Range]) -> None:
        if self.page:
            texts = {part.block: self.view.text_of(part.block) for part in parts}
            self._set_highlights(with_parts(self.page.draft.highlights, parts, texts))
            self._show_page()

    def _remove(self, chosen: list[Highlight]) -> None:
        if self.page:
            self._set_highlights(without(self.page.draft.highlights, chosen))
            self._show_page()
            self._end_selection()

    def _end_selection(self) -> None:
        self.clear_selection()
        if self.view.cursor:
            self.view.place(Cursor(self.view.cursor.at))

    # Notes

    def action_inline_note(self) -> None:
        if not self.page:
            return
        self._keep_note()
        parts = self.view.parts()
        if not parts:
            self.view.show_cursor()
            return
        last = parts[-1]
        if not (self.view.mode == "cursor" and touched(self.page.draft.highlights, last)):
            self._mark(parts)
        [highlight, *_] = touched(self.page.draft.highlights, last)
        self._end_selection()
        self._write_note(highlight.id, f"Note: {' '.join(highlight.quote.split())}", highlight.note or "")

    def action_note(self) -> None:
        self._keep_note()
        if self.page:
            self._write_note(None, "Note", self.page.draft.note)

    def _write_note(self, on: str | None, label: str, text: str) -> None:
        self.writing_on = on
        self.notes.write(label, text)
        self._place_notes()
        self._draw_keys()

    def on_notes_panel_written(self) -> None:
        if self.unkept is None:
            self.unkept = self.set_timer(KEEP_AFTER_S, self._keep_note)

    def _keep_note(self) -> None:
        """Reads the box, so a character that you typed a moment ago is never lost."""
        if self.unkept:
            self.unkept.stop()
            self.unkept = None
        if not self.page or not self.notes.writing:
            return
        draft, text = self.page.draft, self.notes.text
        if self.writing_on:
            changed = with_note(draft.highlights, self.writing_on, text)
            if changed != draft.highlights:
                self._set_highlights(changed)
        elif text != draft.note:
            self._store(replace(draft, note=text), lambda: self.reader.drafts.save_note(draft.article.key, text))

    def _close_note(self) -> None:
        self._keep_note()
        self.notes.close()
        self._place_notes()
        self.view.focus()
        self._show_page()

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

    def _advance(self) -> None:
        face = bar_face(self.mood, self.tick)
        self.tick += 1
        if (key := f"{face.plain}{face.style}") != self.face:
            self.face = key
            self.query_one("#face", Static).update(face)

    def _set_mood(self, mood: Mood) -> None:
        self.mood, self.tick = mood, 0

    def action_escape(self) -> None:
        """Ends the innermost thing."""
        if self.notes.focused:
            self._close_note()
        elif self.view.text_selection:
            self.clear_selection()
        elif self.view.cursor:
            self.view.place(Cursor(self.view.cursor.at) if self.view.cursor.selecting else None)
        elif self.notes.writing:
            self._close_note()
        else:
            self.action_back()

    def action_back(self) -> None:
        self.cancel.set()
        self.dismiss()

    def action_save(self) -> None:
        self._keep_note()
        if self.page:
            self.main.save(self._entry, self._saved)

    def _saved(self, result: Path | str) -> None:
        if isinstance(result, Path) and self.is_attached:
            self._set_mood("done")
            self.set_timer(CHEER_S, lambda: self._set_mood("reading"))
