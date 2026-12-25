# /// script
# requires-python = ">=3.14"
# dependencies = ["textual==8.2.8"]
# ///
"""Compares two ways to move the sentence cursor in the reader (plan R5a).

uv run spikes/highlight_cursor.py always      the cursor is always on, and j and k move it
uv run spikes/highlight_cursor.py on-demand   j and k scroll, and v shows the cursor
uv run spikes/highlight_cursor.py measure     counts key presses and times the keys for both

The article is sample text, repeated to the length that --words gives. Its sentences average 18 words, the same as
the five newest posts on Paul's blog on 2026-12-25.
"""

import argparse
import asyncio
import bisect
import math
import re
import statistics
import time
from dataclasses import dataclass, replace
from itertools import cycle, islice
from typing import Literal

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.geometry import Size
from textual.widget import Widget
from textual.widgets import Static

Variant = Literal["always", "on-demand"]
SCROLL_LINES = 3
CONTEXT_LINES = 4

SAMPLE = """\
# The boring database
I have shipped the same boring database for nine years, across three products and two changes of job. \
**Writes from many machines are the real limit**, and I have hit that limit exactly once in all of that time. \
Reads never came close to a limit, even on the day that a much larger site linked to us.
This post is the long answer to a short question that a friend asked me over lunch last month. It starts with a \
power cut in a small office, and it ends with a very dull backup script that I still run every night.
# What broke first
The first product had forty customers and one server, and nobody who worked on it ever thought about the database. \
Then we added a second server for safety, and from that morning both of them wanted to write to the same file.
> A lock is a queue that nobody designed, and you only learn its length on the worst day of the year.
We tried to retry the failed writes, and then we tried to retry them again with a longer delay between each one. \
In the end we put **one process in front of the file** and sent every write through it, and the errors stopped.
# What I check now
- Count the machines that need to write, and if the answer is one, stop there and keep the single file.
- Measure the longest write and not the average write, because the longest one is the one that holds the lock.
- Restore a backup on a clean machine every month, because a backup that you never restored is only a guess.
# The backup script
The script copies the file, opens the copy on another machine, and counts the rows in the four largest tables. \
If a count is lower than it was yesterday, the script sends me an email with both of the numbers in it. \
It has sent two of those emails in nine years, and both times it was right and I was very glad to have it.
Most small services never need more than this, and the ones that do will tell you long before it hurts. Measure \
your own writes for a week before you decide, because your service could be the exception that proves me wrong.
"""


@dataclass(frozen=True)
class Block:
    text: str
    kind: Literal["heading", "text", "quote", "item"]
    bold: tuple[tuple[int, int], ...]
    sentences: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Cursor:
    block: int
    start: int
    end: int
    selecting: bool = False


def to_block(line: str) -> Block:
    kinds = {"# ": "heading", "> ": "quote", "- ": "item"}
    kind = kinds.get(line[:2], "text")
    source = line[2:] if kind != "text" else line
    text, bold = "", []
    for i, part in enumerate(source.split("**")):
        if i % 2:
            bold.append((len(text), len(text) + len(part)))
        text += part
    sentences = tuple(m.span() for m in re.finditer(r"\S.*?(?:[.!?](?=\s|$)|$)", text))
    return Block(text, kind, tuple(bold), sentences)


def article(words: int) -> list[Block]:
    sample = [to_block(line) for line in SAMPLE.splitlines()]
    size = sum(len(block.text.split()) for block in sample)
    return list(islice(cycle(sample), len(sample) * max(1, math.ceil(words / size))))


def line_starts(text: str, width: int) -> list[int]:
    starts, line = [0], 0
    for word in re.finditer(r"\S+", text):
        if word.end() - line > width and word.start() > line:
            line = word.start()
            starts.append(line)
    return starts


class Paragraph(Widget):
    """Wraps its own text, so the app knows the line of each character."""

    DEFAULT_CSS = """
    Paragraph { height: auto; margin-bottom: 1; }
    Paragraph.quote, Paragraph.item { padding-left: 2; }
    """

    def __init__(self, block: Block) -> None:
        super().__init__(classes=block.kind)
        self.block = block
        self.marks: list[tuple[int, int]] = []
        self.cursor: Cursor | None = None

    def get_content_height(self, container: Size, viewport: Size, width: int) -> int:
        return len(line_starts(self.block.text, width))

    def line_of(self, position: int) -> int:
        return bisect.bisect_right(line_starts(self.block.text, self.content_size.width), position) - 1

    def render(self) -> Text:
        chars = list(self.block.text)
        for start in line_starts(self.block.text, self.content_size.width)[1:]:
            chars[start - 1] = "\n"  # Replaces a space, so character positions do not move.
        base = {"heading": "bold #a6e3a1", "quote": "italic #a6adc8"}.get(self.block.kind, "#cdd6f4")
        text = Text("".join(chars), style=base)
        for start, end in self.block.bold:
            text.stylize("bold", start, end)
        for start, end in self.marks:
            text.stylize("#1e1e2e on #f9e2af", start, end)
        if self.cursor:
            on_mark = any(start < self.cursor.end and self.cursor.start < end for start, end in self.marks)
            colour = "#89b4fa" if self.cursor.selecting else "#fab387" if on_mark else "#cdd6f4"
            text.stylize(f"#1e1e2e on {colour}", self.cursor.start, self.cursor.end)
        return text


class Reader(App[None]):
    CSS = """
    Screen { background: #1e1e2e; color: #cdd6f4; }
    #title, #keys { height: 1; padding: 0 1; color: #a6adc8; }
    #title { text-style: bold; margin-bottom: 1; }
    #article { padding: 0 2; scrollbar-size-vertical: 1; scrollbar-color: #45475a; scrollbar-background: #1e1e2e; }
    #side { width: 24; padding: 0 1; border-left: solid #45475a; display: none; }
    Screen.wide #side { display: block; }
    """
    BINDINGS = [
        Binding("j", "step(1)", priority=True),
        Binding("k", "step(-1)", priority=True),
        Binding("space,pagedown", "page(1)", priority=True),
        Binding("pageup", "page(-1)", priority=True),
        Binding("v", "select", priority=True),
        Binding("w", "word(1)", priority=True),
        Binding("b", "word(-1)", priority=True),
        Binding("h", "highlight", priority=True),
        Binding("escape", "back", priority=True),
        Binding("q", "quit", priority=True),
    ]
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, variant: Variant, words: int = 0) -> None:
        super().__init__()
        self.variant = variant
        self.blocks = article(words)
        self.stops = [(b, start, end) for b, block in enumerate(self.blocks) for start, end in block.sentences]
        self.cursor: Cursor | None = None

    def compose(self) -> ComposeResult:
        yield Static("The boring database", id="title")
        with Horizontal():
            yield VerticalScroll(*(Paragraph(block) for block in self.blocks), id="article", can_focus=False)
            yield Static(id="side")
        yield Static(id="keys")

    def on_mount(self) -> None:
        self.pane = self.query_one("#article", VerticalScroll)
        self.paragraphs = list(self.query(Paragraph))
        self.refresh_side()
        self.place(Cursor(*self.stops[0]) if self.variant == "always" else None)

    def on_resize(self) -> None:
        self.screen.set_class(self.size.width >= 80, "wide")

    # The cursor

    def place(self, cursor: Cursor | None, follow: bool = True) -> None:
        for each in (self.cursor, cursor):
            if each:
                self.paragraphs[each.block].cursor = cursor if cursor and cursor.block == each.block else None
                self.paragraphs[each.block].refresh()
        self.cursor = cursor
        self.query_one("#keys", Static).update(self.hints())
        if cursor and follow:
            self.call_after_refresh(self.keep_in_view)

    def hints(self) -> str:
        if self.cursor and self.cursor.selecting:
            return "w: add word  b: drop word  h: highlight  Esc: cancel"
        if self.variant == "always":
            return "j/k: sentence  Space: page  v: select  h: highlight"
        if self.cursor:
            return "j/k: sentence  v: select  h: highlight  Esc: scroll"
        return "j/k: scroll  Space: page  v: pick a sentence"

    def lines_of(self, cursor: Cursor) -> tuple[int, int]:
        paragraph = self.paragraphs[cursor.block]
        top = paragraph.virtual_region.y
        return top + paragraph.line_of(cursor.start), top + paragraph.line_of(cursor.end - 1)

    def keep_in_view(self) -> None:
        if not self.cursor:
            return
        first, last = self.lines_of(self.cursor)
        top, height = self.pane.scroll_offset.y, self.pane.scrollable_content_region.height
        if last + CONTEXT_LINES >= top + height:
            self.scroll_lines(min(last + CONTEXT_LINES - height + 1, first))
        elif first - CONTEXT_LINES < top:
            self.scroll_lines(first - CONTEXT_LINES)

    def scroll_lines(self, y: float) -> None:
        self.pane.scroll_to(y=y, animate=False, immediate=True)

    def in_view(self, cursor: Cursor) -> bool:
        first, last = self.lines_of(cursor)
        top = self.pane.scroll_offset.y
        return top <= last and first < top + self.pane.scrollable_content_region.height

    def first_in_view(self) -> Cursor:
        top = self.pane.scroll_offset.y
        index = bisect.bisect_left(self.stops, top, key=lambda stop: self.lines_of(Cursor(*stop))[0])
        return Cursor(*self.stops[min(index, len(self.stops) - 1)])

    # The keys

    def action_step(self, by: int) -> None:
        if self.cursor is None:
            self.scroll_lines(self.pane.scroll_offset.y + by * SCROLL_LINES)
            return
        if not self.in_view(self.cursor):
            self.place(self.first_in_view(), follow=False)
            return
        index = bisect.bisect_right(self.stops, (self.cursor.block, self.cursor.start), key=lambda stop: stop[:2]) - 1
        self.place(Cursor(*self.stops[max(0, min(index + by, len(self.stops) - 1))]))

    def action_page(self, by: int) -> None:
        height = self.pane.scrollable_content_region.height
        self.scroll_lines(self.pane.scroll_offset.y + by * (height - 2))
        if self.cursor:
            self.place(self.first_in_view(), follow=False)

    def action_select(self) -> None:
        if self.cursor is None:
            self.place(self.first_in_view(), follow=False)
        else:
            self.place(replace(self.cursor, selecting=True))

    def action_word(self, by: int) -> None:
        if not self.cursor or not self.cursor.selecting:
            return
        ends = [m.end() for m in re.finditer(r"\S+", self.blocks[self.cursor.block].text)]
        if by > 0:
            end = next((end for end in ends if end > self.cursor.end), self.cursor.end)
        else:
            end = next((end for end in reversed(ends) if self.cursor.start < end < self.cursor.end), self.cursor.end)
        self.place(replace(self.cursor, end=end))

    def action_highlight(self) -> None:
        if not self.cursor:
            return
        marks = self.paragraphs[self.cursor.block].marks
        old = [mark for mark in marks if mark[0] < self.cursor.end and self.cursor.start < mark[1]]
        if old:
            marks[:] = [mark for mark in marks if mark not in old]
        else:
            marks.append((self.cursor.start, self.cursor.end))
        self.place(replace(self.cursor, selecting=False))
        self.refresh_side()

    def action_back(self) -> None:
        if self.cursor and self.cursor.selecting:
            index = bisect.bisect_right(self.stops, (self.cursor.block, self.cursor.start), key=lambda s: s[:2]) - 1
            self.place(Cursor(*self.stops[index]))
        elif self.variant == "on-demand":
            self.place(None)

    def refresh_side(self) -> None:
        quotes = [p.block.text[start:end] for p in self.paragraphs for start, end in sorted(p.marks)]
        side = Text(f"Highlights {len(quotes)}\n", style="bold #f9e2af")
        side.append("\n\n".join(quotes), style="not bold #cdd6f4")
        self.query_one("#side", Static).update(side)


async def presses_to_end(variant: Variant, key: str, words: int) -> int:
    app = Reader(variant, words)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        count = 0
        while app.pane.scroll_offset.y < app.pane.max_scroll_y:
            await pilot.press(key)
            await pilot.pause()
            count += 1
        return count


async def key_delay(variant: Variant, key: str, words: int, highlights: int) -> list[float]:
    app = Reader(variant, words)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        for paragraph in [p for p in app.paragraphs if p.block.kind == "text"][:highlights]:
            paragraph.marks.append(paragraph.block.sentences[0])
        app.refresh_side()
        await pilot.press("space")
        times = []
        for _ in range(40):
            start = time.perf_counter()
            await pilot.press(key)
            await pilot.pause()
            times.append((time.perf_counter() - start) * 1000)
        return times


async def measure() -> None:
    size = sum(len(block.text.split()) for block in article(4000))
    print(f"Key presses to reach the end of {size} words at 80x24")
    for variant in ("always", "on-demand"):
        for key in ("j", "space"):
            print(f"  {variant:10} {key:6} {await presses_to_end(variant, key, 4000)}")
    print(
        "Time for one key in 10,000 words with 50 highlights. z does nothing, so it shows the cost of the test driver"
    )
    for variant in ("always", "on-demand"):
        for key in ("j", "z"):
            times = await key_delay(variant, key, 10_000, 50)
            print(f"  {variant:10} {key:6} median {statistics.median(times):.0f} ms  worst {max(times):.0f} ms")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["always", "on-demand", "measure"])
    parser.add_argument("--words", type=int, default=4000)
    args = parser.parse_args()
    if args.mode == "measure":
        asyncio.run(measure())
    else:
        Reader(args.mode, args.words).run()


if __name__ == "__main__":
    main()
