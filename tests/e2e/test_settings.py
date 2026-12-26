from pathlib import Path

import pytest

from smolreader.config import THEMES
from tests.e2e.sites import Web
from tests.e2e.terminal import Terminal
from tests.e2e.test_real_app import SIZES, ready, start
from tests.ollama import FakeOllama, installed, use_ollama

LONG_MODEL = "hf.co/bartowski/Llama-3.2-3B-Instruct-GGUF:Q4_K_M"


def background(theme: str) -> tuple[int, ...]:
    return tuple(bytes.fromhex(THEMES[theme].background[1:]))


def settings(term: Terminal) -> dict[str, str]:
    lines = [line for line in term.lines()[2:12] if line]
    return {line[3:14].strip(): line[14:] for line in lines}


def fits(term: Terminal) -> bool:
    return all(line.rstrip() == line and len(line) <= term.cols for line in term.lines())


@pytest.mark.parametrize("size", SIZES)
def test_change_the_settings_and_start_again(home: Path, web: Web, ollama: FakeOllama, size: tuple[int, int]):
    use_ollama(home / ".config/smolreader", ollama.url)
    ollama.models = installed("gemma4:e4b", LONG_MODEL)
    other = home / "Documents/Obsidian Vaults/Work, research and everything else"
    other.mkdir()
    with start(home, size) as term:
        ready(term)
        term.press("left")
        assert "c: settings" in term.lines()[-1]
        term.press("c")
        term.wait_for("Settings")
        before = {
            "Vault": "~/Documents/Obsidian Vaults/My Vault",
            "Folder": "Reading/Articles from the web",
            "Theme": "Catppuccin Mocha",
            "Model": "gemma4:e4b",
            "Mascot": "Blob",
            "Colour": "Mauve",
            "Size": "Normal",
            "Item": "None",
            "Animation": "Off",
        }
        assert settings(term) == before
        assert term.lines()[-1] == " Enter: change  Ctrl+S: save  Esc: back"

        term.press("enter")
        assert "My Vault" in term.lines()[-1]
        term.press("ctrl+u", "~/Documents/Obsidian Vaults/W", "tab", "enter")
        term.press("down", "down", "enter")
        assert "› Catppuccin Mocha" in term.text()
        term.press("down", "down", "down")
        assert background("catppuccin-latte") in term.backgrounds
        term.press("enter", "down", "enter")
        term.wait_for(LONG_MODEL)
        assert fits(term) and "╮" in term.lines()[1]
        term.press("down", "enter", "down", "enter", "down", "enter")
        after = before | {"Theme": "Catppuccin Latte", "Model": LONG_MODEL, "Mascot": "Cat"}
        after["Vault"] = "~/Documents/Obsidian Vaults/Work, research and everything else"
        assert settings(term) == after
        assert fits(term) and term.lines()[0] == " smolreader   Settings   Unsaved"

        term.press("escape")
        assert term.lines()[-1] == " Discard changes?  y: discard  Esc: cancel"
        term.press("escape", "ctrl+s")
        term.wait_for("Saved")
        assert term.lines()[0] == " smolreader   Settings"
        term.press("escape")
        ready(term)
        term.press("right", "s")
        term.wait_for("Saved: ")
        assert len(list(other.glob("Reading/Articles from the web/*.md"))) == 1

    with start(home, size) as again:
        ready(again)
        assert background("catppuccin-latte") in again.backgrounds
        assert background("catppuccin-mocha") not in again.backgrounds
        again.press("c")
        assert settings(again) == after


def test_discard_brings_your_theme_back(home: Path, web: Web):
    config = home / ".config/smolreader/config.toml"
    before = config.read_text()
    with start(home) as term:
        ready(term)
        term.press("c", "down", "down", "enter", "G", "enter", "escape", "y")
        ready(term)
        term.backgrounds.clear()
        term.press("question_mark", "escape")  # Draws the whole screen again.
        assert background("catppuccin-mocha") in term.backgrounds
        assert background("classic") not in term.backgrounds
    assert config.read_text() == before


def test_a_broken_file_shows_its_error(home: Path, web: Web):
    with start(home) as term:
        ready(term)
        (home / ".config/smolreader/config.toml").write_text("vault = \n")
        term.press("c")
        term.wait_for("Cannot read")
        assert "Settings" not in term.text()
