"""Runs the real `smolreader` command in a pseudo-terminal, with real files and a web server on this computer.

These tests read the screen, not the state of a widget.
"""

import os
import re
import time
from pathlib import Path

import pytest

from tests.demo import ARTICLE, QUOTE, STORIES
from tests.e2e.sites import Web, environment
from tests.e2e.terminal import Terminal
from tests.ollama import FakeOllama, answer, use_ollama

SIZES = [(80, 24), (100, 30), (160, 45)]
FIRST, SECOND = "Writing a terminal emulator", "Why SQLite is enough for most things"


def start(home: Path, size: tuple[int, int] = (80, 24)) -> Terminal:
    return Terminal(home, size, env=environment(home))


def ready(term: Terminal) -> None:
    term.wait_for("All, 11 articles, updated ")


def row(term: Terminal, text: str) -> str:
    return next((line for line in term.lines() if text in line), "")


def article(term: Terminal) -> list[str]:
    """Without the scroll bar."""
    return [line[:75].rstrip() for line in term.lines()[2:-2]]


@pytest.mark.parametrize("size", SIZES)
def test_refresh_read_save_and_go_back(home: Path, web: Web, size: tuple[int, int]):
    with start(home, size) as term:
        ready(term)
        assert "› " + FIRST in term.text()
        assert row(term, FIRST).split()[-4:] == ["HN", "L", "B", "11h"]
        assert "[red]A list[/red]" in term.text()
        assert all(line.rstrip() == line and len(line) <= size[0] for line in term.lines())

        term.press("j", "enter")
        term.wait_for("I have shipped the same boring database")
        assert "127.0.0.1, 1 min" in term.lines()[0]
        before = article(term)
        term.press("j")
        if size[1] < 45:  # The whole article is on the largest screen.
            assert article(term)[:-3] == before[3:]
            term.press("k")
        assert article(term) == before
        term.press("G")
        assert "Measure your own writes" in term.text()

        term.press("s")
        term.wait_for("Saved: ")
        [note] = home.glob("Documents/Obsidian Vaults/My Vault/Reading/Articles from the web/*.md")
        assert note.name.endswith(f" {SECOND}.md")
        assert "Writes from many machines are the real limit." in note.read_text()

        term.press("escape")
        ready(term)
        assert "› " + SECOND in term.text()

        term.press("left", "down", "down", "down")
        term.wait_for("Saved, 1 article")
        assert SECOND in term.text()
        term.press("enter", "e")
        term.settle(1, 2)
        assert (home / "editor.txt").read_text() == f"{note}\n"
        term.wait_for("Saved, 1 article")


def test_the_browser_hide_later_and_find(home: Path, web: Web):
    with start(home) as term:
        ready(term)
        term.press("d", "o")
        term.settle(1, 2)
        assert sorted((home / "browser.txt").read_text().split()) == [f"{web.url}/2", f"{web.url}/talk/hn/2"]

        term.press("x")
        term.wait_for("All, 10 articles")
        assert FIRST not in term.text()
        assert "› " + SECOND in term.text()

        term.press("l")
        term.wait_for("Added to Later")
        term.press("left", "down")
        term.wait_for("Later, 1 article,")
        assert SECOND in term.text()
        term.press("up", "right", "/", *"synth", "enter")
        term.wait_for("All, 1 of 10 articles")
        assert "› Fixing a 40 year old synth" in term.text()
        assert SECOND not in term.text()
        term.press("escape")
        term.wait_for("All, 10 articles")

    with start(home) as again:
        again.wait_for("All, 10 articles")
        again.press("left", "down")
        again.wait_for("Later, 1 article,")


def test_a_bad_site_does_not_stop_the_others(home: Path, web: Web):
    web.broken.add("bubbles")
    with start(home) as term:
        term.wait_for("Bubbles !")
        term.wait_for("All, 8 articles, updated ")
        term.press("left", *["down"] * 6)
        term.wait_for("Bubbles, 0 articles")
        assert "503" in term.lines()[0]


def seconds(term: Terminal) -> int:
    found = re.search(r"Getting the page  (\d+) s$", term.text(), re.MULTILINE)
    assert found
    return int(found[1])


@pytest.mark.parametrize("size", SIZES)
def test_a_large_page_shows_its_steps_and_loads(home: Path, web: Web, size: tuple[int, int]):
    web.articles["/2"] = "\n\n".join([ARTICLE] * 100)
    with start(home, size) as term:
        ready(term)
        term.press("enter")
        term.wait_for("Reading the article  ")
        assert "✓ Getting the page" in term.text()
        assert "Esc: back" in term.lines()[-1]
        term.wait_for("I have shipped the same boring database")
        assert "Getting the page" not in term.text()
        assert "Reading the article" not in term.text()


def test_a_slow_site_does_not_stop_reading_or_the_exit(home: Path, web: Web):
    web.slow |= {"/feed/paul-writes", "/2"}
    with start(home) as term:
        term.wait_for("All, 11 articles, updating")
        term.press("enter")
        term.wait_for("Getting the page  ")
        before = seconds(term)
        term.settle(2, 2)
        assert seconds(term) > before
        term.press("escape")
        term.wait_for("› " + FIRST)
        term.press("j", "enter")
        term.wait_for("I have shipped the same boring database")
        begin = time.monotonic()
        term.press("ctrl+q")
        term.process.wait(5)
        assert time.monotonic() - begin < 2


def test_a_save_ends_after_you_quit(home: Path, web: Web):
    with start(home) as term:
        ready(term)
        os.write(term.master, b"sq")
        assert term.process.wait(10) == 0
        term.settle(0.5, 1)
        assert "Saving: " + FIRST in term.text()
        assert "Traceback" not in term.text()
    assert len(list(home.glob("Documents/**/*.md"))) == 1


def test_a_save_that_fails_after_you_quit_says_so(home: Path, web: Web):
    web.articles["/2"] = "Members only."
    with start(home) as term:
        ready(term)
        os.write(term.master, b"sq")
        assert term.process.wait(10) == 1
        term.settle(0.5, 1)
        assert "Not saved: " + FIRST in term.text()


def test_a_page_with_no_article_says_why(home: Path, web: Web):
    web.articles["/2"] = "Members only."
    with start(home) as term:
        ready(term)
        term.press("enter")
        term.wait_for("No article text")
        term.press("escape", "s")
        term.wait_for("No article text")


def test_the_menu_of_a_site_is_not_in_the_article(home: Path, web: Web):
    menu = "".join(f'<li><a href="/product/{number}">Product {number}</a>' for number in range(40))
    message = "During an audit we found a backdoor. " * 20
    web.pages["/2"] = (
        f"<title>{FIRST}</title><table width='100%'><tr><td><a href='/'>Home</a><td>"
        f"<div class='nav'><ul>{menu}</ul></div></table><pre>{message}</pre>"
    )
    with start(home) as term:
        ready(term)
        term.press("enter")
        term.wait_for("During an audit we found a backdoor.")
        assert "Product" not in term.text()
        term.press("s")
        term.wait_for("Saved: ")
    [note] = home.glob("Documents/Obsidian Vaults/My Vault/Reading/Articles from the web/*.md")
    assert "Product" not in note.read_text()


def test_an_error_in_the_files_is_one_line(home: Path, web: Web):
    config = home / ".config/smolreader"
    (config / "config.toml").write_text('theme = "nope"\n')
    with start(home) as term:
        term.wait_for("No theme nope")
        ready(term)
        term.press("s")
        term.wait_for("No vault in")
    (config / "sites.toml").write_text("[[site]]\n")
    with start(home) as term:
        term.settle(1, 5)
        assert term.process.wait(5) == 1
        assert "sites.toml" in term.text()
        assert "Traceback" not in term.text()


def test_no_sites(home: Path, web: Web):
    (home / ".config/smolreader/sites.toml").unlink()
    with start(home) as term:
        term.wait_for("No sites")


def test_the_demo_has_the_stories_that_the_tests_name():
    assert [STORIES[number][0] for number in (2, 0)] == [FIRST, SECOND]


def test_highlight_write_notes_quit_and_save(home: Path, web: Web):
    with start(home) as term:
        ready(term)
        term.press("j", "enter")
        term.wait_for("I have shipped the same boring database")
        term.press("v", "j", "h")
        term.wait_for("h: remove")
        term.press("i", *"Steal this", "escape")
        term.wait_for("▌ Steal this")
        term.press("escape", "n", *"Good one")  # And quit, with the box open.
    with start(home) as term:
        ready(term)
        term.press("j", "enter")
        term.wait_for("▌ Steal this")
        assert "Good one" in term.text()
        term.press("s")
        term.wait_for("Saved: ")
        [note] = home.glob("Documents/Obsidian Vaults/My Vault/Reading/Articles from the web/*.md")
        text = note.read_text()
        assert "## Notes\n\nGood one\n" in text
        assert "==Writes from many machines are the real limit.==" in text
        assert "> [!note] Writes from many machines are the real limit.\n> Steal this\n" in text
        term.press("escape")
        ready(term)
        term.press("left", "down", "down")
        term.wait_for("Notes, ")


@pytest.mark.parametrize("size", SIZES)
def test_a_summary_and_your_tags_go_in_the_saved_file(home: Path, web: Web, ollama: FakeOllama, size: tuple[int, int]):
    use_ollama(home / ".config/smolreader", ollama.url)
    ollama.lines = answer("One file is enough.", ["sqlite", "queues"])
    ollama.gate.clear()
    with start(home, size) as term:
        ready(term)
        term.press("j", "enter")
        term.wait_for("I have shipped the same boring database")
        term.press("t")
        term.wait_for("Esc: stop summary")
        ollama.gate.set()
        term.wait_for("t: summary")
        assert article(term)[:4] == ["   Summary", "   One file is enough.", "", "   Article"]

        term.press("T")
        term.wait_for(" Tags  sqlite queues ")
        assert term.lines()[-1].endswith("Enter: save  Esc: cancel")
        term.press(" ", *"Boring", "enter", "G")
        assert "   #sqlite #queues #Boring" in article(term)
        assert all(len(line) <= size[0] for line in term.lines())

        term.press("s")
        term.wait_for("Saved: ")
    [note] = home.glob("Documents/Obsidian Vaults/My Vault/Reading/Articles from the web/*.md")
    text = note.read_text()
    assert '\ntags: ["sqlite", "queues", "Boring"]\n' in text
    assert "\n## Summary\n\n> Written by gemma4:e4b. One file is enough.\n\n## Article\n" in text


def open_second(term: Terminal) -> None:
    ready(term)
    term.press("j", "enter")
    term.wait_for("I have shipped the same boring database")


@pytest.mark.parametrize("size", SIZES)
def test_get_the_page_again_and_save(home: Path, web: Web, size: tuple[int, int]):
    first = "I have shipped the same boring database for nine years."
    with start(home, size) as term:
        open_second(term)
        term.press("v", "h", "j", "i", *"Steal this", "escape", "escape")
        term.wait_for("Highlights 2")
        term.press("s")
        term.wait_for("Saved: ")
        [note] = home.glob("Documents/Obsidian Vaults/My Vault/Reading/Articles from the web/*.md")
        assert f"- {first} [[#^b-1|Go to text]]" in note.read_text()

        web.articles["/0"] = "An update, from today.\n\n" + ARTICLE.replace(first, "I have a new job.")
        term.press("R")
        term.wait_for("Updated, 1 highlight not found")
        assert article(term)[0].startswith("   An update, from today.")
        assert "I have a new job. Writes from many" in term.text()
        assert "▌ Steal this" in term.text()
        assert "Highlights 1" in term.text() and "Not found 1" in term.text()
        assert all(len(line) <= size[0] for line in term.lines())

        assert "An update" not in note.read_text()
        term.press("s")
        end = time.monotonic() + 5
        while "An update" not in note.read_text() and time.monotonic() < end:
            term.settle(0.1, 0.1)
        text = note.read_text()
        assert (
            f"## Highlights\n\n- {QUOTE} [[#^b-2|Go to text]]\n\t- Note: Steal this\n- {first}\n\n## Article\n" in text
        )
        assert f"I have a new job. =={QUOTE}== Reads never were. ^b-2\n\n> [!note] {QUOTE}\n> Steal this\n" in text


@pytest.mark.parametrize("size", SIZES)
def test_a_slow_page_and_a_page_that_can_be_another_one(home: Path, web: Web, size: tuple[int, int]):
    with start(home, size) as term:
        open_second(term)
        web.slow.add("/0")
        term.press("R")
        term.wait_for("Esc: stop  v: highlight  n: note  s: save  ?: help")
        term.press("escape")
        term.wait_for("Esc: back")
        web.slow.clear()

        web.articles["/0"] = "Prove that you are not a robot. " * 10
        for key, then in (("escape", "Esc: back"), ("R", "Updated")):
            term.press("R")
            term.wait_for("R: replace  Esc: keep  70 words, was 186")
            assert "I have shipped the same boring database" in term.text()
            term.press(key)
            term.wait_for(then)
        assert "Prove that you are not a robot." in term.text()
        assert "I have shipped" not in term.text()


def test_an_old_article_goes_when_the_app_starts(home: Path, web: Web):
    drafts = home / ".local/share/smolreader/drafts"
    with start(home) as term:
        open_second(term)
        term.press("escape", "k", "enter")
        term.wait_for("I have shipped the same boring database")
        term.press("n", *"Mine", "escape")
    assert len(list(drafts.iterdir())) == 2
    then = time.time() - 31 * 24 * 3600
    for path in drafts.glob("*/*"):
        os.utime(path, (then, then))
    with start(home) as term:
        ready(term)
        [left] = drafts.iterdir()
        assert (left / "note.md").read_text() == "Mine"
        requests = len(web.asked)
        term.press("j", "enter")
        term.wait_for("I have shipped the same boring database")
        assert web.asked[requests:] == ["/0"]
