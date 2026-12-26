from collections.abc import Sequence
from dataclasses import dataclass, replace
from urllib.parse import urlsplit

from rich.cells import cell_len, set_cell_size
from rich.text import Text

from smolreader.highlights import in_order, placed
from smolreader.lists import Entry
from smolreader.model import Article
from smolreader.prose import Prose, plain, to_prose
from smolreader.store.drafts import Draft
from smolreader.tui.theme import colors

NOTE_BAR = "▌ "
WORDS_PER_MINUTE = 230


@dataclass(frozen=True)
class Page:
    """`article` is the parsed article. It never changes while you write."""

    draft: Draft
    article: Sequence[Prose]

    def proses(self) -> list[Prose]:
        """The summary, the article with each inline note under its paragraph, and the tags."""
        assist = self.draft.assist
        parts: list[Prose] = []
        if assist and assist.summary:
            parts += [plain("label", "Summary"), plain("paragraph", assist.summary), plain("label", "Article")]
        notes: dict[int, list[Prose]] = {}
        for highlight in in_order(self.draft.highlights):
            if highlight.note:
                notes.setdefault(highlight.block, []).append(plain("note", highlight.note.strip(), NOTE_BAR))
        for prose in self.article:
            parts += [prose, *notes.get(prose.number, [])]
        if assist and assist.tags:
            parts.append(plain("tags", " ".join(f"#{tag}" for tag in assist.tags)))
        return parts


def parsed(article: Article) -> list[Prose]:
    found = to_prose(article.markdown, article.url)
    return [prose for prose in found if prose.lines or prose.kind == "rule"]


def page_of(draft: Draft, article: Sequence[Prose]) -> Page:
    texts = {prose.number: prose.text for prose in article}
    return Page(replace(draft, highlights=placed(draft.highlights, texts)), article)


def title_line(entry: Entry, article: Article | None, width: int) -> Text:
    """The title, the host and the time to read."""
    source = article or entry
    rest = urlsplit(source.url).hostname or ""
    if article:
        rest += f", {max(1, round(article.words / WORDS_PER_MINUTE))} min"
    title, room = source.title, width - 3 - cell_len(rest)
    if cell_len(title) > room:
        title = set_cell_size(title, max(0, room - 1)).rstrip() + "…"
    text = Text(title, f"bold {colors.muted}", no_wrap=True)
    return text.append(f"   {rest}", f"not bold {colors.dim}")
