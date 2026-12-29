"""Saves an SVG of each screen at three sizes: `python -m tests.tui.screens OUT`. The data is from tests/demo.py.

`python -m tests.tui.screens OUT list-100x30 tags-80x24` saves only those files.
"""

import asyncio
import os
import sys
import tempfile
import threading
import time
from collections.abc import Collection, Sequence
from dataclasses import replace
from pathlib import Path

from textual.pilot import Pilot
from textual.widgets import Input, TextArea

from smolreader.tui.app import ReaderApp
from tests.demo import ARTICLE, NOW, QUOTE, SUMMARY, DemoReader, add_notes, article, write_home
from tests.ollama import FakeOllama, answer, fake_ollama, use_ollama
from tests.tui.svg import glyphs_to_shapes

SIZES = [(80, 24), (100, 30), (160, 45)]

OPEN = ("down", "enter")
CONFIG = """\
vault = "~/Documents/Obsidian Vaults/My Vault"
folder = "Reading/Articles from the web"
[mascot]
animate = false
"""

SCREENS: dict[str, tuple[Sequence[str], bool]] = {
    "list": ([], False),
    "sites": (["left", "down", "down", "down", "down", "down", "down"], False),
    "find": (["slash", *"tiny"], False),
    "loading-getting": (["enter"], False),
    "loading-reading": (["down", "down", "enter"], False),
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
    "summary-running": ([*OPEN, "t"], False),
    "summary": ([*OPEN, "t"], False),
    "summary-failed": ([*OPEN, "t"], False),
    "tags": ([*OPEN, "T"], True),
    "refetch-running": ([*OPEN, "R"], False),
    "refetch-doubtful": ([*OPEN, "R"], True),
    "refetch-not-found": ([*OPEN, "v", "h", "escape", "R"], True),
    "help": (["question_mark"], False),
    "add": (["a"], False),
    "add-loading": (["a", *"slow.example", "enter"], False),
    "add-no-feed": (["a", *"plain.example", "enter"], False),
    "add-found": (["a", *"quiet.example", "enter"], False),
    "add-next-feed": (["a", *"quiet.example", "enter", "tab"], False),
    "add-done": (["a", *"quiet.example", "enter", "enter"], False),
    "settings": (["c"], False),
    "settings-theme": (["c", *["down"] * 2, "enter", *["down"] * 5], False),
    "settings-model": (["c", *["down"] * 3, "enter"], False),
    "settings-item": (["c", *["down"] * 7, "enter", *["down"] * 9], False),
    "settings-vault": (["c", "enter"], False),
    "settings-vault-refused": (["c", "enter", "x", "enter"], False),
    "settings-discard": (["c", *["down"] * 8, "enter", "escape"], False),
}
"""The keys from the start of the app, and whether the article has notes and a summary."""

REPLIES: dict[str, FakeOllama] = {
    "summary-running": FakeOllama(silent=True),
    "summary-failed": FakeOllama(status=404, lines=[{"error": "model not found"}]),
}

PAGES = {
    "refetch-doubtful": article(markdown="Prove that you are not a robot. " * 10),
    "refetch-not-found": article(markdown=ARTICLE.replace(QUOTE, "Many writers are the real limit.")),
}


def shot(name: str, size: tuple[int, int]) -> str:
    return f"{name}-{size[0]}x{size[1]}"


async def settle(pilot: Pilot, others: Collection[threading.Thread]) -> None:
    """Waits until the app had no thread for 0.4 s. A screen that shows a slow site has one that does not end."""
    quiet, end = 0, time.monotonic() + 5
    while quiet < 4 and time.monotonic() < end:
        await pilot.pause(0.1)
        quiet = 0 if set(threading.enumerate()) - set(others) else quiet + 1


async def shoot(name: str, size: tuple[int, int], out: Path) -> None:
    keys, notes = SCREENS[name]
    reply = REPLIES.get(name, FakeOllama(lines=answer(SUMMARY, ["sqlite", "databases"])))
    with tempfile.TemporaryDirectory() as home, fake_ollama(replace(reply)) as ollama:
        config, data = Path(home) / "config", Path(home) / "data"
        write_home(config, data)
        (config / "config.toml").write_text(CONFIG)
        use_ollama(config, ollama.url)
        if notes:
            add_notes(data)
        reader = DemoReader(config, data, lambda: NOW)
        reader.page = PAGES.get(name)
        app = ReaderApp(reader)
        others = threading.enumerate()
        async with app.run_test(size=size, notifications=True) as pilot:
            await settle(pilot, others)
            for key in keys:
                await pilot.press(key)
                for box in (*app.screen.query(Input), *app.screen.query(TextArea)):
                    box.cursor_blink = False
                await settle(pilot, others)
            path = out / f"{shot(name, size)}.svg"
            path.write_text(glyphs_to_shapes(app.export_screenshot(title="smolreader")), encoding="utf-8")
    print(path)


async def main(out: Path, only: Sequence[str]) -> None:
    if unknown := set(only) - {shot(name, size) for name in SCREENS for size in SIZES}:
        sys.exit(f"Unknown: {', '.join(sorted(unknown))}")
    out.mkdir(parents=True, exist_ok=True)
    for name in SCREENS:  # All apps in a process share one theme and one Smol.
        await asyncio.gather(*(shoot(name, size, out) for size in SIZES if not only or shot(name, size) in only))


if __name__ == "__main__":
    os.environ["TZ"] = "UTC"  # The title bar shows the local time.
    time.tzset()
    asyncio.run(main(Path(sys.argv[1]), sys.argv[2:]))
