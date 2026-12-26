from dataclasses import fields, replace
from pathlib import Path

import pytest

from smolreader.config.edit import KEYS, write_config
from smolreader.config.file import Config, ConfigError, config_path, load
from smolreader.config.mascot import MascotConfig

YOURS = """\
# My settings
vault = "~/Documents/My Vault"  # synced
folder = 'Reading'

# Smol
[mascot]
body = "cat"  # like ours

# The model on the big Mac
[ollama]
url = "http://mac.example:11434"
model = "gemma4:e4b"
"""


@pytest.fixture(autouse=True)
def home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", "/home/paul")


def change(folder: Path, text: str, **values: object) -> str:
    """The new file, after a change of `values` in the settings."""
    config_path(folder).write_text(text, newline="")
    before = load(folder)
    after = replace(before, **values)
    write_config(folder, before, after)
    assert load(folder) == after
    return config_path(folder).read_bytes().decode()


def test_only_the_changed_values_change(tmp_path):
    mascot = MascotConfig(body="octopus", item="crown")
    assert change(tmp_path, YOURS, vault=Path("/home/paul/Notes"), theme="rose-pine", mascot=mascot) == (
        """\
# My settings
vault = "~/Notes"  # synced
folder = 'Reading'
theme = "rose-pine"

# Smol
[mascot]
body = "octopus"  # like ours
item = "crown"

# The model on the big Mac
[ollama]
url = "http://mac.example:11434"
model = "gemma4:e4b"
"""
    )


def test_none_removes_the_key(tmp_path):
    text = change(tmp_path, YOURS, vault=None, model=None)
    assert text == YOURS.replace('vault = "~/Documents/My Vault"  # synced\n', "").replace('model = "gemma4:e4b"\n', "")


@pytest.mark.parametrize(
    ("vault", "written"),
    [
        ("/home/paul", "~"),
        ("/home/paul/a/日本", "~/a/日本"),
        ("/home/paula/x", "/home/paula/x"),
        ("/Volumes/x", "/Volumes/x"),
    ],
)
def test_a_vault_in_your_home_folder_gets_a_tilde(tmp_path, vault, written):
    assert change(tmp_path, "", vault=Path(vault)) == f'vault = "{written}"\n'


def test_keeps_what_you_edit_by_hand_while_the_settings_are_open(tmp_path):
    config_path(tmp_path).write_text(YOURS)
    before = load(tmp_path)
    config_path(tmp_path).write_text(YOURS.replace("'Reading'", "'Web'").replace("[mascot]", "[mascot]\nsize = 'mini'"))
    write_config(tmp_path, before, replace(before, model="qwen4"))
    assert load(tmp_path) == replace(before, folder="Web", mascot=MascotConfig("cat", size="mini"), model="qwen4")


@pytest.mark.parametrize(
    ("text", "result"),
    [
        ("", 'theme = "classic"\n\n[mascot]\nsize = "mini"\n'),
        ('vault = "/v"', 'vault = "/v"\ntheme = "classic"\n\n[mascot]\nsize = "mini"\n'),
        ('vault = "/v"\r\n', 'vault = "/v"\r\ntheme = "classic"\n\n[mascot]\nsize = "mini"\n'),
        ("# Smol\n[mascot]\n", 'theme = "classic"\n\n# Smol\n[mascot]\nsize = "mini"\n'),
        ('mascot = {body = "cat"}  # c\n', 'mascot = {body = "cat",size = "mini"}  # c\ntheme = "classic"\n'),
        ('mascot.body = "cat"\n', 'theme = "classic"\n\nmascot.body = "cat"\nmascot.size = "mini"\n'),
        (
            '[ollama]\nmodel = "a"\n\n# the end\n',
            'theme = "classic"\n\n[ollama]\nmodel = "a"\n\n# the end\n\n[mascot]\nsize = "mini"\n',
        ),
    ],
)
def test_a_new_value_goes_where_it_belongs(tmp_path, text, result):
    config_path(tmp_path).write_text(text, newline="")
    mascot = replace(load(tmp_path).mascot, size="mini")
    assert change(tmp_path, text, theme="classic", mascot=mascot) == result


def test_makes_the_file_and_its_folder(tmp_path):
    folder = tmp_path / "new" / "smolreader"
    write_config(folder, Config(), Config(model="gemma4"))
    assert config_path(folder).read_text() == '[ollama]\nmodel = "gemma4"\n'


def test_no_change_makes_no_file(tmp_path):
    write_config(tmp_path, Config(), Config())
    assert not config_path(tmp_path).exists()


def test_a_link_stays_a_link(tmp_path):
    real = tmp_path / "dotfiles" / "reader.toml"
    real.parent.mkdir()
    real.write_text(YOURS)
    config_path(tmp_path).symlink_to(real)
    write_config(tmp_path, load(tmp_path), replace(load(tmp_path), theme="classic"))
    assert config_path(tmp_path).is_symlink()
    assert 'theme = "classic"\n' in real.read_text()


@pytest.mark.parametrize("text", ["vault = ", 'valut = "/v"\n', '[mascot]\nbody = "dog"\n'])
def test_a_file_with_an_error_does_not_change(tmp_path, text):
    config_path(tmp_path).write_text(text)
    with pytest.raises(ConfigError, match="config.toml"):
        write_config(tmp_path, Config(), Config(theme="classic"))
    assert config_path(tmp_path).read_text() == text


@pytest.mark.parametrize("bad", [{"theme": ""}, {"folder": "../other"}, {"ollama_url": "file:///etc/passwd"}])
def test_a_value_that_load_refuses_is_not_written(tmp_path, bad):
    config_path(tmp_path).write_text(YOURS)
    with pytest.raises(ConfigError):
        write_config(tmp_path, load(tmp_path), replace(load(tmp_path), **bad))
    assert config_path(tmp_path).read_text() == YOURS


def test_a_folder_that_you_cannot_write_in_gives_one_line(tmp_path):
    (tmp_path / "file").write_text("")
    with pytest.raises(ConfigError, match="Cannot (read|write)") as error:
        write_config(tmp_path / "file", Config(), Config(theme="classic"))
    assert "\n" not in str(error.value)


def test_the_file_has_a_place_for_every_setting():
    names = {f.name for f in fields(Config)} - {"mascot"} | {f"mascot.{f.name}" for f in fields(MascotConfig)}
    assert KEYS.keys() == names
