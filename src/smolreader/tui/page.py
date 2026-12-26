from collections.abc import Sequence
from dataclasses import dataclass

from smolreader.highlights import in_order
from smolreader.prose import Prose, plain, to_prose
from smolreader.store.drafts import Draft

NOTE_BAR = "▌ "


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


def page_of(draft: Draft) -> Page:
    article = to_prose(draft.article.markdown, draft.article.url)
    return Page(draft, [prose for prose in article if prose.lines or prose.kind == "rule"])
