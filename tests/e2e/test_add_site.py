import os
import shutil
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.e2e.sites import Web, environment, home_page, rss
from tests.e2e.terminal import Terminal
from tests.e2e.test_real_app import SIZES, start

LONG = "A title that goes on for as long as the widest screen, " * 4


@pytest.fixture
def new_home() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp"))
    yield path
    shutil.rmtree(path)


def find(term: Terminal, address: str) -> None:
    term.press("a")
    term.wait_for("URL")
    term.press(address, "enter")


def fits(term: Terminal) -> bool:
    return all(line.rstrip() == line and len(line) < term.cols for line in term.lines())


@pytest.mark.parametrize("size", SIZES)
def test_the_first_site(new_home: Path, web: Web, size: tuple[int, int]):
    long_path = "/feed-of-a-site-with-a-long-address" * 3
    web.pages |= {
        "/": home_page("/news", long_path),
        "/news": rss("The [red]Daily[/red] News", "One", "[b]Two[/b]", LONG, *"456"),
        long_path: rss("Only a Link", "Seven"),
    }
    with start(new_home, size) as term:
        term.wait_for("No sites")
        assert "a: add" in term.lines()[-1]
        find(term, "not a site")
        term.wait_for("Not a web address")
        term.press("ctrl+u", web.url, "enter")
        term.wait_for("1 of 2")
        assert "Name   The [red]Daily[/red] News" in term.text()
        assert "Tag   TRN" in term.text()
        assert f"Feed   {web.url}/news" in term.text()
        assert term.lines()[6:11] == [" One", " [b]Two[/b]", term.lines()[8], " 4", " 5"]
        assert term.lines()[8].startswith(" A title") and term.lines()[8].endswith("…")
        assert term.lines()[-1] == " Enter: add  Tab: next feed  Esc: cancel"
        assert fits(term)

        term.press("tab")
        term.wait_for("2 of 2")
        assert "Tag   OAL" in term.text() and " Seven" in term.lines()
        assert "…" in term.lines()[4]
        assert fits(term)
        term.press("tab")
        term.wait_for("1 of 2")
        assert web.asked == ["/", "/news", long_path]

        term.press("Daily", "down", "dailies", "enter")
        term.wait_for("Daily, 6 articles, updated ")
        assert "› One" in term.text()
        assert any(line.startswith(" Daily ") for line in term.lines())
        assert term.lines()[2].split()[-2:] == ["dai", "0h"]
        assert web.asked == ["/", "/news", long_path]
    assert (new_home / ".config/smolreader/sites.toml").read_text() == (
        f'[[site]]\nid = "daily"\nname = "Daily"\ntag = "dai"\nurl = "{web.url}/news"\n'
    )
    with start(new_home, size) as again:
        again.wait_for("All, 6 articles, updated ")
        again.press("left")
        assert "a: add site" in again.lines()[-1] and again.lines()[-1].endswith("q: quit")
        assert fits(again)


def test_two_fast_enters_add_one_site_after_the_others(home: Path, web: Web):
    web.pages["/feed"] = rss("Blog", "Post")
    before = (home / ".config/smolreader/sites.toml").read_text()
    with start(home) as term:
        term.wait_for("All, 11 articles, updated ")
        term.press("left")
        find(term, f"{web.url}/feed")
        term.wait_for("Name   Blog")
        os.write(term.master, b"\r\r")
        term.wait_for("Blog, 1 article, updated ")
        assert "Post" in term.text()
    after = (home / ".config/smolreader/sites.toml").read_text()
    assert after.startswith(before) and after.count("[[site]]") == 5


def test_a_page_with_no_feed_and_a_site_that_you_have(home: Path, web: Web):
    web.pages["/page"] = home_page()
    with start(home) as term:
        term.wait_for("All, 11 articles, updated ")
        find(term, f"{web.url}/page")
        term.wait_for("No feed found")
        assert term.lines()[-1] == " Enter: find  Esc: cancel"
        term.press("ctrl+u", f"{web.url}/feed/hn", "enter")
        term.wait_for("Already added: Hacker News")
        assert "No feed found" not in term.text()
        term.press("escape")
        term.wait_for("All, 11 articles, updated ")


def test_the_next_feed_does_not_work(home: Path, web: Web):
    web.pages |= {"/page": home_page("/feed", "/gone", "/feed/hn"), "/feed": rss("Blog", "Post")}
    web.broken.add("/gone")
    with start(home) as term:
        find(term, f"{web.url}/page")
        term.wait_for("1 of 3")
        term.press("Mine", "tab")
        term.wait_for("HTTP 503")
        term.wait_for("1 of 2")
        assert "Name   Mine" in term.text() and " Post" in term.lines()
        term.press("tab")
        term.wait_for("Already added: Hacker News")
        assert " Enter: add  Esc: cancel" in term.lines()
        term.press("enter")
        term.wait_for("Mine, 1 article, updated ")


def test_escape_while_a_site_is_slow(home: Path, web: Web):
    web.slow.add("/feed")
    with start(home) as term:
        term.wait_for("All, 11 articles, updated ")
        find(term, f"{web.url}/feed")
        term.wait_for("Loading")
        assert term.lines()[-1] == " Esc: cancel"
        term.press("escape")
        term.wait_for("All, 11 articles, updated ")
        begin = time.monotonic()
        term.press("ctrl+q")
        term.process.wait(5)
        assert time.monotonic() - begin < 2


def test_a_file_with_an_error_does_not_change(home: Path, web: Web):
    web.pages["/feed"] = rss("Blog", "Post")
    sites = home / ".config/smolreader/sites.toml"
    with start(home) as term:
        find(term, f"{web.url}/feed")
        term.wait_for("Name   Blog")
        sites.write_text("[[site]\n")
        term.press("enter")
        term.wait_for("sites.toml")
        assert "Name   Blog" in term.text()
    assert sites.read_text() == "[[site]\n"


def test_the_add_command(new_home: Path, web: Web):
    web.pages |= {"/": home_page("/news", "/more"), "/news": rss("The [red]News[/red]", *"123456"), "/empty": rss("E")}
    environ = {**environment(new_home), "COLUMNS": "80"}
    with Terminal(new_home, (80, 24), ("add", web.url), environ) as term:
        term.wait_for("Add? [Y/n]:")
        lines = ["Name  The [red]News[/red]", "Tag   TR", f"Feed  {web.url}/news", "", *"12345", ""]
        assert term.lines()[:13] == [*lines, "Other feeds", f"{web.url}/more", ""]
        term.press("n", "enter")
        assert term.process.wait(5) == 0
    assert not (new_home / ".config").exists()
    with Terminal(new_home, (80, 24), ("add", f"{web.url}/empty"), environ) as term:
        term.wait_for("Add? [Y/n]:")
        assert "No articles" in term.lines() and "Other feeds" not in term.text()
        term.press("enter")
        term.wait_for("Added: E")
        assert term.process.wait(5) == 0
    with Terminal(new_home, (80, 24), ("add", f"{web.url}/empty"), environ) as term:
        term.wait_for("Already added: E")
        assert term.process.wait(5) == 1
