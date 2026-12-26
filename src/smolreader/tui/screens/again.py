from dataclasses import replace

from textual.binding import Binding

from smolreader import labels, pages
from smolreader.highlights import NOT_FOUND
from smolreader.model import Article, NoArticle
from smolreader.tui.page import page_of, parsed
from smolreader.tui.screens.open import Doubtful, NewText, OpenArticle, Refetch
from smolreader.tui.widgets.reading import ReadingView


class AgainKeys(OpenArticle):
    BINDINGS = [Binding("R", "again")]

    def keep_note(self) -> None:
        """Stores what is in the box."""
        raise NotImplementedError

    def open_again(self) -> None:
        """You pressed `R` before there was an article."""
        raise NotImplementedError

    def action_again(self) -> None:
        if not self.draft:
            self.open_again()
        elif isinstance(self.request, Doubtful):
            new = self.request.new
            self.set_request(None)
            self._replace(new)
        elif not self.request:
            old, refetch = self.draft.article, Refetch()
            self.start_request(refetch, lambda: self._get(old, refetch), self._got)

    def _get(self, old: Article, refetch: Refetch) -> NewText | NoArticle:
        found = self.reader.get_again(old, refetch.stopped)
        return found if isinstance(found, NoArticle) else NewText(found, parsed(found))

    def _got(self, found: NewText | NoArticle) -> None:
        if not self.draft:
            return
        old = self.draft.article
        if isinstance(found, NoArticle):
            self.main.say(labels.NO_ARTICLE[found.reason], error=True)
        elif found.article == old:
            self.main.say("No change")
        elif why := pages.doubt(old, found.article):
            self.set_request(Doubtful(found, why))
        else:
            self._replace(found)

    def _replace(self, new: NewText) -> None:
        self.keep_note()
        old, drafts = self.draft, self.reader.drafts
        if not old:
            return
        try:
            drafts.save_article(new.article, old.links, old.addresses)
        except OSError as error:
            self.main.say(f"Not stored: {error}", error=True)
            return
        self.page = page_of(replace(old, article=new.article), new.proses)
        draft = self.page.draft
        if draft.highlights != old.highlights:
            self.store(draft, lambda: drafts.save_highlights(draft.article.key, draft.highlights))
        self.query_one(ReadingView).unmark()
        self.show_page()
        lost = sum(highlight.block == NOT_FOUND for highlight in draft.highlights)
        self.main.say(f"Updated, {lost} highlight{'' if lost == 1 else 's'} not found" if lost else "Updated")
