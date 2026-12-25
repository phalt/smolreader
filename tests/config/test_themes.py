from dataclasses import fields
from pathlib import Path

import pytest

from smolreader.config import DEFAULT_THEME, THEMES, Palette, load_themes

EVERY_KEY = """
base = "catppuccin-latte"
label = "Gruvbox"
background = "#282828"
surface = "#1d2021"
panel = "#3c3836"
foreground = "#ebdbb2"
muted = "#a89984"
dim = "#7c6f64"
accent = "#d3869b"
rec = "#fb4934"
bookmark = "#fabd2f"
speaker = "#83a598"
warning = "#fe8019"
success = "#b8bb26"
dark = true
people = ["#83a598", "#b8bb26"]
"""


def test_the_seven_smolscribe_themes_are_built_in(tmp_path: Path):
    themes, errors = load_themes(tmp_path / "themes")
    assert errors == {}
    assert [*themes] == [
        "catppuccin-mocha",
        "catppuccin-macchiato",
        "catppuccin-frappe",
        "catppuccin-latte",
        "rose-pine",
        "tokyo-night",
        "classic",
    ]
    assert DEFAULT_THEME == "catppuccin-mocha"


def test_a_theme_takes_what_it_does_not_set_from_its_base(tmp_path: Path):
    (tmp_path / "paper.toml").write_text('base = "catppuccin-latte"\naccent = "#005F87"\n')
    paper, latte = load_themes(tmp_path)[0]["paper"], THEMES["catppuccin-latte"]
    assert (paper.label, paper.accent) == ("paper", "#005F87")
    assert (paper.background, paper.people, paper.dark) == (latte.background, latte.people, False)


def test_a_file_with_every_smolscribe_key_loads(tmp_path: Path):
    (tmp_path / "gruvbox.toml").write_text(EVERY_KEY)
    themes, errors = load_themes(tmp_path)
    assert errors == {}
    latte = THEMES["catppuccin-latte"]
    assert [f.name for f in fields(Palette) if getattr(themes["gruvbox"], f.name) == getattr(latte, f.name)] == []


def test_two_themes_with_one_label_stay_apart(tmp_path: Path):
    (tmp_path / "mine.toml").write_text('label = "Tokyo Night"')
    assert load_themes(tmp_path)[0]["mine"].label == "Tokyo Night (mine)"


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("bad.toml", b'accent = "purple"', "'accent' must be a colour such as '#cba6f7', got 'purple'"),
        ("bad.toml", b"accent = 5", "'accent' must be a string, got int"),
        ("bad.toml", b'acent = "#ffffff"', "unknown keys: acent"),
        ("bad.toml", b'base = "neon"', "'base' must be one of catppuccin-mocha"),
        ("bad.toml", b"people = []", "'people' must have at least one colour"),
        ("bad.toml", b"people = [1]", "'people' must be a list of strings"),
        ("bad.toml", b'people = ["#ffffff", "red"]', "'people' must be a colour"),
        ("bad.toml", b'dark = "yes"', "'dark' must be true or false"),
        ("bad.toml", b"accent = ", "cannot read the theme"),
        ("bad.toml", b"\xff\xfe", "cannot read the theme"),
        ("classic.toml", b"", "'classic' is a built-in theme"),
        ("my theme.toml", b"", "the file name must have only letters"),
    ],
)
def test_a_bad_file_gives_an_error_and_the_other_themes_still_load(
    tmp_path: Path, name: str, content: bytes, message: str
):
    path = tmp_path / name
    path.write_bytes(content)
    (tmp_path / "good.toml").write_text("")
    themes, errors = load_themes(tmp_path)
    assert [*themes] == [*THEMES, "good"]
    assert [*errors] == [path.stem]
    assert str(errors[path.stem]).startswith(f"{path}: ") and message in str(errors[path.stem])
