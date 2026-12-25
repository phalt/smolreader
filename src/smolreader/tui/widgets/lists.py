"""The sidebar and the list of articles."""

from collections.abc import Collection
from datetime import date, datetime

from rich.cells import cell_len, set_cell_size
from rich.style import Style
from rich.text import Text

from smolreader import labels
from smolreader.lists import Entry, Place
from smolreader.tui.theme import colors
from smolreader.tui.widgets.picker import Picker

AGE_WIDTH = 7


class Sidebar(Picker[Place]):
    def __init__(self) -> None:
        super().__init__(id="places")
        self.failed: Collection[str] = ()
        """The IDs of the sites that did not reply."""

    def draw(self, item: Place, selected: bool, width: int) -> Text:
        colour = colors.accent if selected else colors.foreground
        style = Style(color=colour, bold=selected, bgcolor=colors.panel if selected and self.has_focus else None)
        failed = item.site_id in self.failed
        text = Text(item.name, style)
        text.truncate(width - 2 * failed, overflow="ellipsis")
        if failed:
            text.append(" !", Style(color=colors.rec, bold=True))
        text.pad_right(width - text.cell_len)
        return text


class Articles(Picker[Entry]):
    def __init__(self, now: datetime) -> None:
        super().__init__(id="articles")
        self.now = now

    def draw(self, item: Entry, selected: bool, width: int) -> Text:
        tags_width = max(cell_len(entry.tags) for entry in self.items if entry)
        title_width = max(0, width - 2 - tags_width - AGE_WIDTH - 2)
        colour = colors.accent if selected and self.has_focus else colors.dim if item.opened else colors.foreground
        text = Text("› " if selected else "  ", Style(color=colour, bold=selected))
        title = item.title
        if cell_len(title) > title_width:
            title = set_cell_size(title, title_width - 1).rstrip() + "…"
        text.append(set_cell_size(title, title_width))
        text.append(f"  {item.tags:>{tags_width}}", Style(color=colors.success, bold=False))
        text.append(f"{_when(item.when, self.now):>{AGE_WIDTH - 1}} ", Style(color=colors.dim, bold=False))
        return text


def _when(when: datetime | date | None, now: datetime) -> str:
    match when:
        case None:
            return ""
        case datetime():
            return labels.age(when, now)
        case date():
            return labels.day(when)
