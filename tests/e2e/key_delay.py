"""Measures the time from a key to the first change on the screen, in the real app: `python -m tests.e2e.key_delay`.

Each number must be less than 100 ms (R4 in spec/plan.md).
"""

import os
import select
import statistics
import tempfile
import time
from pathlib import Path

from tests.demo import ARTICLE
from tests.e2e.sites import environment, make_home, serve
from tests.e2e.terminal import Terminal

WORDS = 10_000
PAGE_BYTES = 1_100_000


def delay(term: Terminal, key: str) -> float:
    """In milliseconds."""
    term.settle(0.15, 0.4)
    before = term.text()
    start = time.perf_counter()
    os.write(term.master, key.encode())
    while term.text() == before:
        if not select.select([term.master], [], [], 3)[0]:
            raise AssertionError(f"{key!r} changed nothing")
        term.feed(os.read(term.master, 65536))
    return (time.perf_counter() - start) * 1000


def report(name: str, delays: list[float]) -> None:
    print(f"{name:36} {len(delays):3} keys  median {statistics.median(delays):3.0f} ms  worst {max(delays):3.0f} ms")


def main() -> None:
    with serve() as web, tempfile.TemporaryDirectory(prefix="home-") as folder:
        home = Path(folder)
        make_home(home, web)
        web.articles["/2"] = ARTICLE * (WORDS // len(ARTICLE.split()) + 1)
        web.articles["/0"] = ARTICLE * (PAGE_BYTES // len(web.page("/1").encode()) + 100)
        with Terminal(home, (100, 30), env=environment(home)) as term:
            term.wait_for("All, 11 articles, updated ")
            term.press("enter")
            term.wait_for("I have shipped", 30)
            report(f"j in {len(web.articles['/2'].split())} words", [delay(term, "j") for _ in range(30)])
            term.press("escape")
            term.wait_for("› Writing")
            term.press("j", "s")
            delays = []
            while "Saved: " not in term.text():
                delays.append(delay(term, "j" if len(delays) % 4 < 2 else "k"))
            report(f"j in the list, reading {len(web.page('/0')) / 1e6:.1f} MB", delays)


if __name__ == "__main__":
    main()
