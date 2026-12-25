from pathlib import Path

import pytest

from smolreader.config.file import Config, ConfigError, load


def write(folder: Path, text: str) -> Path:
    (folder / "config.toml").write_text(text, encoding="utf-8")
    return folder


def test_the_default_folder_is_reading(tmp_path):
    assert load(write(tmp_path, 'vault = "/notes/日本"')) == Config(Path("/notes/日本"), "Reading")


def test_finds_your_home_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", "/home/paul")
    config = load(write(tmp_path, 'vault = "~/Documents/My Vault"\nfolder = "Reading/Articles"'))
    assert config == Config(Path("/home/paul/Documents/My Vault"), "Reading/Articles")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "No vault"),
        ('folder = "Reading"', "No vault"),
        ("vault = ", "Cannot read"),
        ("vault = 3", "vault must be text"),
        ('vault = ""', "vault must be text"),
        ('vault = "notes"', "vault must be a full path: notes"),
        ('vault = "~no-such-user/notes"', "vault must be a full path"),
        ('vault = "/notes"\nfolder = ["a"]', "folder must be text"),
        ('vault = "/notes"\nfolder = "../other"', "folder must be inside the vault: ../other"),
        ('vault = "/notes"\nfolder = "/other"', "folder must be inside the vault: /other"),
        ('vault = "/notes"\nvalut = "/notes"\nfoldr = "a"', "Unknown key in .*: foldr, valut"),
    ],
)
def test_a_mistake_gives_one_clear_line(tmp_path, text, message):
    with pytest.raises(ConfigError, match=message) as error:
        load(write(tmp_path, text))
    assert "\n" not in str(error.value)


def test_no_config_file(tmp_path):
    with pytest.raises(ConfigError, match="No config file: .*config.toml"):
        load(tmp_path)


def test_a_file_that_is_not_text(tmp_path):
    (tmp_path / "config.toml").write_bytes(b"vault = '\xff'")
    with pytest.raises(ConfigError, match="Cannot read"):
        load(tmp_path)
