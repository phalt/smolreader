from pathlib import Path

import pytest

from smolreader.assist import Ollama
from smolreader.config.file import Config, ConfigError, load
from smolreader.config.mascot import MascotConfig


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
        ("vault = ", "Cannot read"),
        ("vault = 3", "'vault' must be a string"),
        ('vault = ""', "'vault' must not be empty"),
        ('vault = "notes"', "vault must be a full path: notes"),
        ('vault = "~no-such-user/notes"', "vault must be a full path"),
        ('vault = "/notes"\nfolder = ["a"]', "'folder' must be a string"),
        ('vault = "/notes"\nfolder = "../other"', "folder must be inside the vault: ../other"),
        ('vault = "/notes"\nfolder = "/other"', "folder must be inside the vault: /other"),
        ('vault = "/notes"\nvalut = "/notes"\nfoldr = "a"', "config.toml: unknown keys: foldr, valut"),
        ('theme = ""', "'theme' must not be empty"),
        ('mascot = "cat"', r"\[mascot\]: expected a table"),
        ('[mascot]\nbody = "dog"', r"config.toml \[mascot\]: 'body' must be one of blob, cat, octopus"),
        ("[mascot]\nhat = 1", r"config.toml \[mascot\]: unknown keys: hat"),
        ('ollama = "gemma4"', r"\[ollama\]: expected a table"),
        ('[ollama]\nmodel = ""', r"config.toml \[ollama\]: 'model' must not be empty"),
        ('[ollama]\nmodel = "a"\nurl = "localhost:11434"', "'url' must be an http or https address"),
        ('[ollama]\nurl = "file:///etc/passwd"', "'url' must be an http or https address"),
        ("[ollama]\nnum_ctx = 0", "'num_ctx' must be a whole number above 0, got 0"),
        ("[ollama]\nnum_ctx = true", "'num_ctx' must be a whole number above 0, got True"),
        ("[ollama]\nnum_ctx = 1.5", "'num_ctx' must be a whole number above 0, got 1.5"),
        ('[ollama]\nmodle = "a"', r"config.toml \[ollama\]: unknown keys: modle"),
    ],
)
def test_a_mistake_gives_one_clear_line(tmp_path, text, message):
    with pytest.raises(ConfigError, match=message) as error:
        load(write(tmp_path, text))
    assert "\n" not in str(error.value)


def test_no_config_file_gives_the_defaults(tmp_path):
    assert load(tmp_path) == Config(None, "Reading", "catppuccin-mocha", MascotConfig())


def test_reads_the_theme_and_the_mascot(tmp_path):
    config = load(write(tmp_path, 'theme = "my-theme"\n[mascot]\nbody = "cat"\nanimate = false'))
    assert config == Config(theme="my-theme", mascot=MascotConfig(body="cat", animate=False))


def test_reads_the_model(tmp_path):
    assert load(write(tmp_path, '[ollama]\nmodel = "gemma4:e4b"')).ollama == Ollama(
        "http://localhost:11434", "gemma4:e4b", 32768
    )
    text = '[ollama]\nmodel = "gemma4:e4b"\nurl = "https://mac.example/ollama"\nnum_ctx = 8192'
    assert load(write(tmp_path, text)).ollama == Ollama("https://mac.example/ollama", "gemma4:e4b", 8192)


@pytest.mark.parametrize("text", ["[ollama]", '[ollama]\nurl = "http://localhost:11434"'])
def test_no_model_is_not_a_mistake(tmp_path, text):
    assert load(write(tmp_path, text)).ollama is None


def test_a_file_that_is_not_text(tmp_path):
    (tmp_path / "config.toml").write_bytes(b"vault = '\xff'")
    with pytest.raises(ConfigError, match="Cannot read"):
        load(tmp_path)
