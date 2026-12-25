"""Saves SVG screenshots of Smol in a small host app into the folder given: `python -m tests.tui.shots OUT`."""

import asyncio
import sys
from itertools import batched
from pathlib import Path

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Static

from smolreader.config import MASCOT_BODIES, MASCOT_ITEMS, THEMES, MascotConfig
from smolreader.tui.theme import colors, use_theme
from smolreader.tui.widgets.smol import FACES, FRAME_S, MOODS, Mood, Smol, bar_face, frame_at, render, use_mascot
from smolreader.tui.widgets.sprites import draw
from tests.tui.svg import glyphs_to_shapes

Picture = tuple[str, Text]
ROWS = "smolreader||All|Later|Notes|Saved||Hacker News|Lobsters|Bubbles|Paul Writes|".split("|")


class Sheet(App):
    """Pictures of Smol in rows, each with a label."""

    CSS = "Horizontal { height: auto; } Vertical { width: 23; height: auto; margin: 0 0 1 1; } Static { height: auto; }"

    def __init__(self, pictures: list[Picture], columns: int) -> None:
        super().__init__()
        self.pictures, self.columns = pictures, columns

    def on_mount(self) -> None:
        use_theme(self, "catppuccin-mocha")

    def compose(self) -> ComposeResult:
        for row in batched(self.pictures, self.columns, strict=False):
            with Horizontal():
                for label, text in row:
                    with Vertical():
                        yield Static(label)
                        yield Static(text)


class Sidebar(App):
    """The sidebar of the mock: 16 cells, then the separator."""

    CSS = "#side { width: 16; height: 24; } #line { width: 1; }"

    def __init__(self, theme_name: str, mood: Mood) -> None:
        super().__init__()
        self.theme_name, self.mood = theme_name, mood

    def compose(self) -> ComposeResult:
        use_theme(self, self.theme_name)
        with Horizontal():
            with Vertical(id="side"):
                yield Static("\n".join(ROWS))
                yield Smol(self.mood)
            yield Static(Text("\n".join("│" * 23), colors.dim), id="line")
            yield Static(Text(f" {colors.label}\n\n › Why SQLite is enough\n\n ") + bar_face(self.mood))


def moods() -> list[Picture]:
    return [
        (f"{mood} {name}", render(draw("blob", "normal", None, name)))
        for mood, script in MOODS.items()
        for name in dict.fromkeys(name for name, _ in script)
    ]


def faces() -> list[Picture]:
    return [(mood, Text("\n").join(bar_face(mood, tick) for tick in _starts(mood))) for mood in FACES]


def _starts(mood: Mood) -> list[int]:
    script = FACES[mood]
    return [sum(ticks for _, ticks in script[:i]) for i in range(len(script))]


def bodies(size: str) -> list[Picture]:
    return [
        (f"{body} {mood}", render(draw(body, size, None, frame_at(MOODS[mood], 0))))
        for body in MASCOT_BODIES
        for mood in MOODS
    ]


def items() -> list[Picture]:
    return [
        (f"{item} {name}", render(draw("blob", "normal", item, name)))
        for item in MASCOT_ITEMS[1:]
        for name in ("read", "up_left", "think3", "cheer", "sleep2")
    ]


async def shoot(app: App, size: tuple[int, int], path: Path) -> None:
    async with app.run_test(size=size) as pilot:
        await pilot.pause(FRAME_S)
        path.write_text(glyphs_to_shapes(app.export_screenshot(title=path.stem)), encoding="utf-8")
    print(path)


async def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    use_mascot(MascotConfig())
    sheets = {
        "moods": (moods(), 5),
        "faces": (faces(), 5),
        "bodies": (bodies("normal"), 5),
        "mini": (bodies("mini"), 5),
        "items": (items(), 5),
    }
    for name, (pictures, columns) in sheets.items():
        rows = [
            max(text.plain.count("\n") + 1 for _, text in row) + 2 for row in batched(pictures, columns, strict=False)
        ]
        await shoot(Sheet(pictures, columns), (columns * 24 + 1, sum(rows) + 1), out / f"{name}.svg")
    for theme in THEMES:
        await shoot(Sidebar(theme, "reading"), (44, 24), out / f"sidebar-{theme}.svg")
    for mood in MOODS:
        await shoot(Sidebar("catppuccin-latte", mood), (44, 24), out / f"light-{mood}.svg")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
