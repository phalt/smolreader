import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Input

from smolreader.api import Reader
from smolreader.config import THEMES, MascotConfig
from smolreader.config.file import Config, load
from smolreader.tui.app import ReaderApp
from smolreader.tui.screens.choice import ChoiceScreen
from smolreader.tui.screens.confirm import ConfirmScreen
from smolreader.tui.screens.line import LineScreen
from smolreader.tui.screens.listing import ListScreen
from smolreader.tui.screens.settings import FIELDS, SettingsScreen
from smolreader.tui.widgets.smol import Smol
from tests.demo import NOW, write_home
from tests.ollama import MODEL, closed_port_url, installed
from tests.tui.conftest import until

Steps = Callable[[Pilot], Awaitable[None]]


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    write_home(tmp_path / "config", tmp_path / "data")
    (tmp_path / "Vaults" / "Mine").mkdir(parents=True)
    write(tmp_path / "config", 'vault = "~/Vaults/Mine"\n[mascot]\nanimate = false\n')
    return tmp_path / "config"


def write(config: Path, text: str) -> None:
    (config / "config.toml").write_text(text)


@pytest.fixture
def drive(config: Path, tmp_path: Path) -> Callable[..., None]:
    async def run(steps: Steps, size: tuple[int, int], opens: bool) -> None:
        app = ReaderApp(Reader(config, tmp_path / "data", lambda: NOW))
        async with app.run_test(size=size, notifications=True) as pilot:
            await until(pilot, lambda: "11 articles" in shown(pilot))
            await pilot.press("c")
            if opens:
                assert isinstance(app.screen, SettingsScreen)
            await steps(pilot)

    return lambda steps, size=(80, 24), opens=True: asyncio.run(run(steps, size, opens))


def shown(pilot: Pilot, at: int = -1) -> str:
    """What a screen shows. Screen -2 is the one below the top."""
    strips = pilot.app.screen_stack[at]._compositor.render_strips()
    return "\n".join(strip.text.rstrip() for strip in strips)


def row(pilot: Pilot, label: str, at: int = -1) -> str:
    [line] = [line for line in shown(pilot, at).split("\n") if line[3:].startswith(label)]
    return line[14:]


def said(pilot: Pilot) -> list[str]:
    return [notification.message for notification in pilot.app._notifications]


def background(pilot: Pilot) -> str:
    """Without the alpha, because the screen of a list is clear."""
    return pilot.app.screen.styles.background.hex[:7].lower()


async def go(pilot: Pilot, label: str) -> None:
    """Opens the row."""
    labels = [field.label for field in FIELDS if field]
    await pilot.press("g", *["down"] * labels.index(label), "enter")
    await pilot.pause()


def test_shows_the_settings_and_one_smol(drive):
    async def steps(pilot: Pilot) -> None:
        values = ["~/Vaults/Mine", "Reading", "Catppuccin Mocha", "None", "Blob", "Mauve", "Normal", "None", "Off"]
        assert [row(pilot, field.label) for field in FIELDS if field] == values
        assert pilot.app.screen.query_one(Smol).region.bottom < 24
        assert "Unsaved" not in shown(pilot)
        await pilot.press("escape")
        assert isinstance(pilot.app.screen, ListScreen)

    drive(steps)


def test_change_everything_and_save(drive, config, tmp_path, ollama):
    write(config, f'vault = "~/Vaults/Mine"  # mine\n[mascot]\nanimate = false\n[ollama]\nurl = "{ollama.url}"\n')
    (tmp_path / "Vaults" / "Other").mkdir()

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Vault")
        await pilot.press(*["backspace"] * 4, "o")
        await pilot.pause(0.1)  # For the folder name in grey.
        await pilot.press("tab", "enter")
        assert row(pilot, "Vault") == "~/Vaults/Other"
        await go(pilot, "Folder")
        await pilot.press("/", *"New", "enter")
        await go(pilot, "Theme")
        await pilot.press("G", "enter")
        await go(pilot, "Model")
        await until(pilot, lambda: MODEL in shown(pilot))
        await pilot.press("down", "enter")
        for label, downs in {"Mascot": 1, "Colour": 2, "Size": 1, "Item": 9}.items():
            await go(pilot, label)
            await pilot.press(*["down"] * downs, "enter")
        await go(pilot, "Animation")
        values = ["Reading/New", "smolscribe classic", MODEL, "Cat", "Red", "Mini", "Crown", "On"]
        assert [row(pilot, field.label) for field in FIELDS[1:] if field] == values
        assert "Unsaved" in shown(pilot).split("\n")[0]
        assert "Other" not in (config / "config.toml").read_text()

        await pilot.press("ctrl+s")
        assert said(pilot) == ["Saved"]
        assert "Unsaved" not in shown(pilot)
        await pilot.press("escape")
        assert isinstance(pilot.app.screen, ListScreen)

    drive(steps)
    assert (config / "config.toml").read_text() == (
        'vault = "~/Vaults/Other"  # mine\nfolder = "Reading/New"\ntheme = "classic"\n'
        '[mascot]\nanimate = true\nbody = "cat"\ncolour = "red"\nsize = "mini"\nitem = "crown"\n'
        f'[ollama]\nurl = "{ollama.url}"\nmodel = "{MODEL}"\n'
    )


def test_a_theme_shows_while_you_move_and_escape_brings_yours_back(drive):
    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Theme")
        await pilot.press("down", "down", "down")
        await pilot.pause()
        assert background(pilot) == THEMES["catppuccin-latte"].background
        await pilot.press("escape")
        await pilot.pause()
        assert background(pilot) == THEMES["catppuccin-mocha"].background
        assert "Unsaved" not in shown(pilot)

    drive(steps)


def test_smol_puts_an_item_on_while_you_move(drive):
    async def steps(pilot: Pilot) -> None:
        smol = pilot.app.screen.query_one(Smol)
        await go(pilot, "Item")
        for key, height in {"down": 9, "g": 8, "G": 9, "escape": 8}.items():
            await pilot.press(key)
            await pilot.pause()
            assert smol.region.height == height
        assert "Unsaved" not in shown(pilot)

    drive(steps)


@pytest.mark.parametrize(
    ("keys", "theme"), [(["y"], "catppuccin-mocha"), (["escape", "ctrl+s", "escape"], "rose-pine")]
)
def test_leave_with_changes(drive, config, keys, theme):
    before = load(config)

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Theme")
        await pilot.press("down", "down", "down", "down", "enter")
        await go(pilot, "Mascot")
        await pilot.press("down", "enter", "escape")
        assert isinstance(pilot.app.screen, ConfirmScreen)
        assert "Discard changes?  y: discard  Esc: cancel" in shown(pilot)
        await pilot.press(*keys)
        await pilot.pause()
        assert isinstance(pilot.app.screen, ListScreen)
        assert background(pilot) == THEMES[theme].background

    drive(steps)
    saved = theme == "rose-pine"
    after = replace(before, theme=theme, mascot=replace(before.mascot, body="cat"))
    assert load(config) == (after if saved else before)


def test_smol_fits_the_list_again_after_a_new_size(drive):
    async def steps(pilot: Pilot) -> None:
        [listing] = [screen for screen in pilot.app.screen_stack if isinstance(screen, ListScreen)]
        smol = listing.query_one(Smol)
        assert not smol.display
        await go(pilot, "Size")
        await pilot.press("down", "enter", "ctrl+s", "escape")
        await pilot.pause()
        assert smol.display and smol.region.size == (10, 5)

    drive(steps, size=(80, 20))


@pytest.mark.parametrize(
    ("label", "typed", "reason"),
    [
        ("Vault", "~/Vaults/Nope", "Not a folder: ~/Vaults/Nope"),
        ("Vault", "~/config/config.toml", "Not a folder: ~/config/config.toml"),
        ("Vault", "Vaults/Mine", "vault must be a full path: Vaults/Mine"),
        ("Vault", "~nobody-here/x", "vault must be a full path: ~nobody-here/x"),
        ("Folder", "../Other", "folder must be inside the vault: ../Other"),
        ("Folder", "/etc", "folder must be inside the vault: /etc"),
    ],
)
def test_a_wrong_folder_changes_nothing_and_stays_on_the_line(drive, label, typed, reason):
    async def steps(pilot: Pilot) -> None:
        await go(pilot, label)
        await pilot.press("ctrl+u", *typed, "enter")
        assert said(pilot) == [reason]
        assert pilot.app.screen.query_one(Input).value == typed
        await pilot.press("escape")
        assert "Unsaved" not in shown(pilot)

    drive(steps)


@pytest.mark.parametrize(("label", "value"), [("Vault", "None"), ("Folder", "Reading")])
def test_an_empty_line_gives_the_default(drive, label, value):
    async def steps(pilot: Pilot) -> None:
        await go(pilot, label)
        await pilot.press("ctrl+u", "enter")
        assert row(pilot, label) == value

    drive(steps)


def choices(pilot: Pilot) -> list[str]:
    assert isinstance(pilot.app.screen, ChoiceScreen)
    picker = pilot.app.screen.choices
    return [("› " if at == picker.cursor else "") + item.label for at, item in enumerate(picker.items) if item]


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (None, ["› None", "gemma4:latest", "qwen4:8b"]),
        ("gemma4", ["None", "› gemma4:latest", "qwen4:8b"]),
        ("llama9:1b", ["None", "› llama9:1b", "gemma4:latest", "qwen4:8b"]),
    ],
)
def test_the_models_and_the_one_that_you_have(drive, config, ollama, model, expected):
    ollama.models = installed("gemma4:latest", "qwen4:8b")
    write(config, f'[ollama]\nurl = "{ollama.url}"\n' + (f'model = "{model}"\n' if model else ""))

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Model")
        await until(pilot, lambda: len(choices(pilot)) > 1)
        assert choices(pilot) == expected
        await pilot.press("enter")
        assert "Unsaved" not in shown(pilot)
        await go(pilot, "Model")
        await until(pilot, lambda: len(choices(pilot)) > 1)
        await pilot.press("G", "enter")
        assert row(pilot, "Model") == "qwen4:8b"

    drive(steps)


def test_type_the_model_when_ollama_is_off(drive, config):
    url = closed_port_url()
    write(config, f'[ollama]\nurl = "{url}"\n')

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Model")
        await until(pilot, lambda: isinstance(pilot.app.screen, LineScreen))
        assert said(pilot) == [f"No reply from {url}"]
        await pilot.press(*"gemma4", "enter")
        assert row(pilot, "Model") == "gemma4"

    drive(steps)


@pytest.mark.parametrize("works", [True, False])
def test_a_late_list_of_models_after_escape_does_nothing(drive, config, ollama, works):
    write(config, f'[ollama]\nurl = "{ollama.url}"\n')
    ollama.status = 200 if works else 500
    ollama.gate.clear()

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Model")
        assert "Loading" in shown(pilot)
        await pilot.press("enter", "escape")
        await go(pilot, "Colour")
        ollama.gate.set()
        await pilot.pause(0.3)
        assert "Lavender" in shown(pilot)
        assert said(pilot) == []

    drive(steps)


def test_a_file_with_an_error_does_not_open(drive, config):
    write(config, "[mascot]\n")

    async def steps(pilot: Pilot) -> None:
        await pilot.press("escape")
        write(config, 'thme = "classic"\n')
        await pilot.press("c")
        assert isinstance(pilot.app.screen, ListScreen)
        assert said(pilot) == [f"{config}/config.toml: unknown keys: thme"]

    drive(steps)


def test_a_save_that_fails_keeps_your_changes(drive, config):
    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Animation")
        write(config, "vault = \n")
        await pilot.press("ctrl+s")
        assert said(pilot)[0].startswith("Cannot read ")
        assert row(pilot, "Animation") == "On" and "Unsaved" in shown(pilot)
        write(config, "# Repaired\n")
        await pilot.press("ctrl+s")
        assert said(pilot)[1:] == ["Saved"]

    drive(steps)
    assert (config / "config.toml").read_text() == "# Repaired\n\n[mascot]\nanimate = true\n"


def test_your_own_themes_and_the_error_of_a_broken_one(drive, config):
    (config / "themes").mkdir()
    (config / "themes" / "sea.toml").write_text('label = "The Sea"\nbackground = "#001122"\n')
    (config / "themes" / "bad.toml").write_text('background = "blue"\n')

    async def steps(pilot: Pilot) -> None:
        await go(pilot, "Theme")
        assert said(pilot) == [f"{config}/themes/bad.toml: 'background' must be a colour such as '#cba6f7', got 'blue'"]
        await pilot.press("G", "enter")
        await pilot.pause()
        assert row(pilot, "Theme") == "The Sea"
        assert background(pilot) == "#001122"

    drive(steps)


def test_a_theme_that_is_not_there_shows_its_name(drive, config):
    write(config, 'theme = "gone"\n')

    async def steps(pilot: Pilot) -> None:
        assert row(pilot, "Theme") == "gone"

    drive(steps)
    assert load(config) == Config(theme="gone", mascot=MascotConfig())
