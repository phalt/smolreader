"""Measures the time from a key to the first change on the screen, in the real app: `python -m tests.e2e.key_delay`.

Each number must be less than 100 ms (R4, R5 and R7 in spec/plan.md).
"""

import os
import select
import statistics
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

from tests.demo import ARTICLE
from tests.e2e.sites import environment, make_home, serve
from tests.e2e.terminal import Terminal
from tests.ollama import FakeOllama, fake_ollama, use_ollama

WORDS = 10_000
HIGHLIGHTS = 50
KEYS = 20
PAGE_BYTES = 1_100_000
TOKENS_PER_S = 50


def delay(term: Terminal, key: str, colours: bool = False) -> float:
    """In milliseconds. With `colours`, the text does not have to change, only a row above the footer."""
    term.settle(0.15, 0.4)
    before = term.text()
    term.drawn.clear()
    start = time.perf_counter()
    os.write(term.master, key.encode())
    while not min(term.drawn, default=term.rows) < term.rows - 1 if colours else term.text() == before:
        if not select.select([term.master], [], [], 3)[0]:
            raise AssertionError(f"{key!r} changed nothing")
        term.feed(os.read(term.master, 65536))
    return (time.perf_counter() - start) * 1000


def report(name: str, delays: list[float]) -> None:
    print(f"{name:36} {len(delays):3} keys  median {statistics.median(delays):3.0f} ms  worst {max(delays):3.0f} ms")


def tokens() -> Iterator[object]:
    """A model that writes and does not stop."""
    while True:
        yield {"message": {"content": "word "}, "done": False}
        time.sleep(1 / TOKENS_PER_S)


def main() -> None:
    model = FakeOllama(lines=tokens())
    with serve() as web, fake_ollama(model), tempfile.TemporaryDirectory(prefix="home-") as folder:
        home = Path(folder)
        make_home(home, web)
        use_ollama(home / ".config/smolreader", model.url)
        web.articles["/2"] = ARTICLE * (WORDS // len(ARTICLE.split()) + 1)
        web.articles["/0"] = ARTICLE * (PAGE_BYTES // len(web.page("/1").encode()) + 100)
        with Terminal(home, (100, 30), env=environment(home)) as term:
            term.wait_for("All, 11 articles, updated ")
            term.press("enter")
            term.wait_for("I have shipped", 30)
            report(f"j in {len(web.articles['/2'].split())} words", [delay(term, "j") for _ in range(KEYS)])
            term.press("t")
            term.wait_for("Esc: stop summary")
            report("j while a summary runs", [delay(term, "j") for _ in range(KEYS)])
            assert "Esc: stop summary" in term.text()
            term.press("escape", "v")
            report("j with the cursor", [delay(term, "j", True) for _ in range(KEYS)])
            report("h, the first highlight", [delay(term, "h", True)])
            os.write(term.master, b"jh" * (HIGHLIGHTS - 2) + b"j")
            term.wait_for(f"Highlights {HIGHLIGHTS - 1}")
            report(f"j with {HIGHLIGHTS - 1} highlights", [delay(term, "j", True) for _ in range(KEYS)])
            report("h, the last highlight", [delay(term, "h", True)])
            term.press("escape")
            report("j with no cursor", [delay(term, "j") for _ in range(KEYS)])
            term.press("n")
            report("a letter in the note", [delay(term, letter) for letter in "Steal"])
            term.press("escape", "escape")
            term.wait_for("› Writing")
            term.press("j", "s")
            delays = []
            while "Saved: " not in term.text():
                delays.append(delay(term, "j" if len(delays) % 4 < 2 else "k"))
            report(f"j in the list, reading {len(web.page('/0')) / 1e6:.1f} MB", delays)


if __name__ == "__main__":
    main()
