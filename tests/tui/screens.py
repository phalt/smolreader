"""Saves an SVG of each screen at three sizes: `python -m tests.tui.screens OUT`. The data is from tests/demo.py."""

import asyncio
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from textual.pilot import Pilot

from smolreader.tui.app import ReaderApp
from tests.demo import NOW, DemoReader, add_notes, write_home
from tests.tui.svg import glyphs_to_shapes

SIZES = [(80, 24), (100, 30), (160, 45)]

OPEN = ("down", "enter")

SCREENS: dict[str, tuple[Sequence[str], bool]] = {
    "list": ([], False),
    "sites": (["left", "down", "down", "down", "down", "down", "down"], False),
    "find": (["slash", *"tiny"], False),
    "article": (["down", "enter"], False),
    "article-end": (["down", "enter", "j", "j", "j", "j", "j", "j"], False),
    "article-notes": (["down", "enter"], True),
    "cursor": ([*OPEN, "v", "j"], False),
    "selection": ([*OPEN, "v", "j", "v", "w", "w"], False),
    "highlighted": ([*OPEN, "v", "j", "h"], False),
    "inline-note": ([*OPEN, "v", "j", "i", *"Steal this for the queue."], False),
    "note": ([*OPEN, "n"], True),
    "note-article": ([*OPEN, "n", "tab", "v"], True),
    "remove": ([*OPEN, "v", "j", "h"], True),
    "help": (["question_mark"], False),
    "add": (["a"], False),
    "add-loading": (["a", *"slow.example", "enter"], False),
    "add-no-feed": (["a", *"plain.example", "enter"], False),
    "add-found": (["a", *"quiet.example", "enter"], False),
    "add-next-feed": (["a", *"quiet.example", "enter", "tab"], False),
    "add-done": (["a", *"quiet.example", "enter", "enter"], False),
}
"""The keys from the start of the app, and whether the article has notes and a summary."""


async def settle(pilot: Pilot) -> None:
    """Waits for the threads that read files."""
    for _ in range(4):
        await pilot.pause(0.1)


async def shoot(name: str, size: tuple[int, int], out: Path) -> None:
    keys, notes = SCREENS[name]
    with tempfile.TemporaryDirectory() as home:
        config, data = Path(home) / "config", Path(home) / "data"
        write_home(config, data)
        if notes:
            add_notes(data)
        app = ReaderApp(DemoReader(config, data, lambda: NOW))
        async with app.run_test(size=size) as pilot:
            await settle(pilot)
            for key in keys:
                await pilot.press(key)
                await settle(pilot)
            path = out / f"{name}-{size[0]}x{size[1]}.svg"
            path.write_text(glyphs_to_shapes(app.export_screenshot(title="smolreader")), encoding="utf-8")
    print(path)


async def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    await asyncio.gather(*(shoot(name, size, out) for name in SCREENS for size in SIZES))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
