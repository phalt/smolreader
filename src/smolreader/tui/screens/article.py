import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.timer import Timer
from textual.widgets import Static

from smolreader import labels
from smolreader.api import Reader
from smolreader.highlights import Range, around, touched, with_note, with_parts, without
from smolreader.lists import Entry
from smolreader.model import Highlight, NoArticle, Step
from smolreader.store.drafts import Draft
from smolreader.tui.page import Page, page_of, parsed, title_line
from smolreader.tui.screens.again import AgainKeys
from smolreader.tui.screens.confirm import ConfirmScreen
from smolreader.tui.screens.open import Doubtful
from smolreader.tui.screens.summary import SummaryKeys
from smolreader.tui.widgets.keybar import KeyBar
from smolreader.tui.widgets.loading import Loading
from smolreader.tui.widgets.notes import NotesPanel
from smolreader.tui.widgets.reading import Cursor, ReadingView
from smolreader.tui.widgets.smol import Face

KEEP_AFTER_S = 0.3
WIDE = 100
"""From this width, the box for a note goes beside the article. Below it, the box has the lower half."""


class ArticleScreen(SummaryKeys, AgainKeys):
    CSS = """
    #body { padding: 1 0; }
    #message { width: 1fr; padding: 0 3; display: none; }
    #body.half { layout: vertical; }
    #body.half NotesPanel { width: 100%; height: 50%; border-left: none; border-top: solid $panel; padding: 0 3; }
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
        self.failed = False
        """The app could not read the page."""
        self.steps: Loading | None = None
        self.writing_on: str | None = None
        """The ID of the highlight whose note is in the box, or None for the general note."""
        self.unkept: Timer | None = None

    @property
    def entry(self) -> Entry:
        return self._entry

    def compose(self) -> ComposeResult:
        yield Static(classes="bar", id="title")
        with Horizontal(id="body"):
            yield Static(id="message")
            yield ReadingView()
            yield NotesPanel()
        yield KeyBar()

    def on_mount(self) -> None:
        self.view, self.notes = self.query_one(ReadingView), self.query_one(NotesPanel)
        self.keys, self.face = self.query_one(KeyBar), self.query_one(Face)
        self.view.focus()
        self._draw_keys()
        self._draw_title()
        self._open()

    def on_unmount(self) -> None:
        """You can also quit."""
        self.cancel.set()
        self.keep_note()

    def on_resize(self) -> None:
        self._draw_title()
        self._place_notes()

    def _open(self) -> None:
        self.failed = False
        self.face.set_mood("looking_up")
        self.query_one("#message").display = False
        main = self.main

        def step(started: Step) -> None:
            main.call_later(self._begin, started)

        main.in_background(lambda: self._read(step), self._show)

    def open_again(self) -> None:
        if self.failed:
            self._open()

    def _read(self, step: Callable[[Step], None]) -> Page | NoArticle:
        found = self.reader.open(self._entry, self.cancel, step)
        if isinstance(found, NoArticle):
            return found
        draft = self.reader.drafts.load(found.key)
        return page_of(draft or Draft(found), parsed(found))

    def _begin(self, step: Step) -> None:
        if self.cancel.is_set() or not self.is_attached:
            return
        if self.steps:
            self.steps.begin(step)
        else:
            self.steps = Loading(step)
            self.query_one("#body").mount(self.steps, before=0)

    def _show(self, result: Page | NoArticle) -> None:
        if self.cancel.is_set():
            return
        self.face.set_mood("reading")
        if self.steps:
            self.steps.remove()
            self.steps = None
        if isinstance(result, NoArticle):
            message = self.query_one("#message", Static)
            message.update(f"{labels.NO_ARTICLE[result.reason]}\n\nR: get again  o: browser")
            message.display = True
            self.failed = True
            return
        self.page = result
        self.mark_opened(self._entry)
        self.show_page()

    def show_page(self) -> None:
        if self.page:
            self.view.show(self.page.proses(), self.page.draft.highlights)
            self.notes.show(self.page.draft)
            self._draw_title()
            self._draw_keys()

    def _place_notes(self) -> None:
        wide = self.size.width >= WIDE
        self.notes.set_class(wide, "wide")
        self.query_one("#body").set_class(self.notes.writing and not wide, "half")

    @property
    def mode(self) -> str:
        """What the footer shows."""
        mode = self.view.mode
        if self.notes.writing:
            return "writing" if self.notes.focused else "beside" if mode == "reading" else mode
        if mode == "reading":
            return "elsewhere" if self.selections else self.request_mode or mode
        return mode

    def _draw_keys(self) -> None:
        why = self.request.why if isinstance(self.request, Doubtful) else ""
        self.keys.show(self.mode, "remove" if self._chosen() else "highlight", why)

    def on_reading_view_changed(self) -> None:
        self._draw_keys()

    def on_descendant_focus(self) -> None:
        self._draw_keys()

    def on_mouse_move(self) -> None:
        self.view.pointer_moved()

    def on_text_selected(self) -> None:
        self.view.dragging = False
        self._draw_keys()

    def request_changed(self) -> None:
        self._draw_keys()
        if isinstance(self.request, Doubtful):
            self.face.set_mood("reading")
            if self.mode != "doubtful":
                self.main.say(f"New text: {self.request.why}")
        else:
            self.face.set_mood("thinking" if self.request else "reading")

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
            self.store(draft, lambda: self.reader.drafts.save_highlights(draft.article.key, highlights))
            if self.notes.writing and self.writing_on and self.writing_on not in {h.id for h in highlights}:
                self._close_note()

    def action_highlight(self) -> None:
        if not self.page:
            return
        self.keep_note()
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
            self.show_page()

    def _remove(self, chosen: list[Highlight]) -> None:
        if self.page:
            self._set_highlights(without(self.page.draft.highlights, chosen))
            self.show_page()
            self._end_selection()

    def _end_selection(self) -> None:
        self.clear_selection()
        if self.view.cursor:
            self.view.place(Cursor(self.view.cursor.at))

    # Notes

    def action_inline_note(self) -> None:
        if not self.page:
            return
        self.keep_note()
        parts = self.view.parts()
        if not parts:
            self.view.show_cursor()
            return
        last = parts[-1]
        if not (self.view.mode == "cursor" and touched(self.page.draft.highlights, last)):
            self._mark(parts)
        found = touched(self.page.draft.highlights, last)
        highlight = next((highlight for highlight in found if highlight.note), found[0])
        self._end_selection()
        self._write_note(highlight.id, f"Note: {' '.join(highlight.quote.split())}", highlight.note or "")
        self.call_after_refresh(self.view.reveal, last)

    def action_note(self) -> None:
        self.keep_note()
        if self.page:
            self._write_note(None, "Note", self.page.draft.note)

    def _write_note(self, on: str | None, label: str, text: str) -> None:
        self.writing_on = on
        self.notes.write(label, text)
        self._place_notes()
        self._draw_keys()

    def on_notes_panel_written(self) -> None:
        if self.unkept is None:
            self.unkept = self.set_timer(KEEP_AFTER_S, self.keep_note)

    def keep_note(self) -> None:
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
            self.store(replace(draft, note=text), lambda: self.reader.drafts.save_note(draft.article.key, text))

    def _close_note(self) -> None:
        self.keep_note()
        self.notes.close()
        self._place_notes()
        self.view.focus()
        self.show_page()

    def _draw_title(self) -> None:
        article = self.page.draft.article if self.page else None
        self.query_one("#title", Static).update(title_line(self._entry, article, self.size.width - 2))

    def action_escape(self) -> None:
        """Ends the innermost thing."""
        if self.notes.focused:
            self._close_note()
        elif self.selections:
            self.clear_selection()
            self._draw_keys()
        elif self.view.cursor:
            self.view.place(Cursor(self.view.cursor.at) if self.view.cursor.selecting else None)
        elif self.notes.writing:
            self._close_note()
        elif self.request:
            self.stop_request()
        else:
            self.action_back()

    def action_back(self) -> None:
        self.cancel.set()
        self.stop_request()
        self.dismiss()

    def action_save(self) -> None:
        self.keep_note()
        if self.page:
            self.main.save(self._entry, self._saved)

    def _saved(self, result: Path | str) -> None:
        if isinstance(result, Path) and self.is_attached:
            self.face.cheer()
