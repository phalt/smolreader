from datetime import timedelta
from pathlib import Path

import pytest

from smolreader import doctor
from smolreader.assist import AssistFailed
from smolreader.config import THEMES
from smolreader.config.fields import FormatError
from smolreader.config.file import Config
from smolreader.doctor import Check, check_ollama, check_site, check_theme, check_vault
from smolreader.fetch import Fetcher, FetchFailed
from smolreader.model import Site
from smolreader.store.snapshots import Snapshot
from tests.demo import NOW, SITES, sightings, write_home, write_sites
from tests.ollama import MODEL, use_ollama

URL = "http://localhost:11434"


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    write_home(tmp_path / "config", tmp_path / "data")
    (tmp_path / "Vault").mkdir()
    write(tmp_path, 'vault = "~/Vault"\n')
    return tmp_path


def write(home: Path, text: str) -> None:
    (home / "config" / "config.toml").write_text(text)


def run(home: Path) -> dict[str, Check]:
    return {check.name: check for check in doctor.run(home / "config", home / "data", lambda: NOW)}


def test_everything_is_good(home, ollama):
    use_ollama(home / "config", ollama.url)
    write_sites(home / "config", [site for site in SITES if site.id != "bubbles"])
    assert list(run(home).values()) == [
        Check("Config", "ok", "~/config/config.toml"),
        Check("Theme", "ok", "Catppuccin Mocha"),
        Check("Vault", "ok", "~/Vault"),
        Check("Hacker News", "ok", "5 articles"),
        Check("Lobsters", "ok", "5 articles"),
        Check("Paul Writes", "ok", "1 article"),
        Check("Ollama", "ok", MODEL),
    ]


def test_a_new_home_has_nothing_that_is_wrong(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    found = run(tmp_path)
    assert {name: check.status for name, check in found.items()} == {
        "Config": "unset",
        "Theme": "ok",
        "Vault": "unset",
        "Sites": "unset",
        "Ollama": "unset",
    }
    assert found["Vault"].fix == "Press c in smolreader"
    assert found["Sites"].fix == "Press a in smolreader"


def test_a_broken_config_does_not_stop_the_sites(home):
    write(home, 'valut = "~/Vault"\n')
    found = run(home)
    error = f"{home}/config/config.toml: unknown keys: valut"
    assert found["Config"] == Check("Config", "fail", error, "Edit ~/config/config.toml")
    assert found["Lobsters"].status == "ok"
    assert not {"Vault", "Ollama"} & found.keys()


def test_a_broken_sites_file_does_not_stop_the_others(home):
    (home / "config" / "sites.toml").write_text("[[site]]\n")
    found = run(home)
    error = f"{home}/config/sites.toml: site 1: id is missing"
    assert found["Sites"] == Check("Sites", "fail", error, "Edit ~/config/sites.toml")
    assert (found["Vault"].status, found["Ollama"].status) == ("ok", "unset")


def test_a_data_folder_that_cannot_be_made(home):
    (home / "file").write_text("")
    found = {check.name: check for check in doctor.run(home / "config", home / "file", lambda: NOW)}
    assert found["Sites"].status == "fail" and str(home / "file") in found["Sites"].detail


@pytest.mark.parametrize(
    ("config", "detail"),
    [
        ('vault = "~/Nope"', "Not a folder: ~/Nope"),
        ('vault = "~/config/config.toml"', "Not a folder: ~/config/config.toml"),
        ('vault = "~/Vault"\nfolder = "a.md/Reading"', "Not a folder: ~/Vault/a.md"),
        ('vault = "~/Vault"\nfolder = "New/Reading"', None),
    ],
)
def test_the_vault(home, config, detail):
    (home / "Vault" / "a.md").write_text("")
    write(home, config)
    before = sorted(home.rglob("*"))
    expected = Check("Vault", "fail", detail, "Press c in smolreader") if detail else Check("Vault", "ok", "~/Vault")
    assert run(home)["Vault"] == expected
    assert sorted(home.rglob("*")) == before


@pytest.mark.parametrize(
    ("name", "detail"), [("listdir", "Cannot read ~/Vault"), ("access", "Cannot write in ~/Vault")]
)
def test_a_vault_that_the_system_refuses(home, monkeypatch, name, detail):
    """Root can read and write everything, so a file mode cannot show this in a cloud session."""

    def refuse(path: Path, *_: int) -> bool:
        if name == "listdir":
            raise PermissionError(path)
        return False

    monkeypatch.setattr(doctor.os, name, refuse)
    assert run(home)["Vault"].detail == detail


def test_the_theme_that_you_named():
    error = FormatError("/c/themes/bad.toml", "'dark' must be true or false, got str")
    assert check_theme("rose-pine", THEMES, {}) == Check("Theme", "ok", "Rosé Pine")
    assert check_theme("gone", THEMES, {}) == Check("Theme", "fail", "No theme gone", "Press c in smolreader")
    assert check_theme("bad", THEMES, {"bad": error}) == Check("Theme", "fail", str(error), "Edit /c/themes/bad.toml")


def test_no_vault():
    assert check_vault(None, None).status == "unset"


def test_a_site_with_its_last_error_and_an_empty_one():
    site = Site("a", "A Blog", "A", "https://a.example/feed", 30)
    failed = Snapshot(live=sightings(SITES[0]), error="HTTP 404")
    fix = "Check https://a.example/feed in ~/sites.toml"
    assert check_site(site, failed, "~/sites.toml") == Check("A Blog", "fail", "HTTP 404", fix)
    assert check_site(site, Snapshot(), "~/sites.toml") == Check("A Blog", "ok", "0 articles")


@pytest.mark.parametrize(
    ("model", "found", "expected"),
    [
        (None, (), ("unset", "No model", "Press c in smolreader")),
        ("gemma4", ("gemma4:latest",), ("ok", "gemma4", "")),
        ("gemma4", ("gemma4:e4b",), ("fail", "No model gemma4 in Ollama", "ollama pull gemma4")),
        ("a", AssistFailed("unreachable", "x"), ("fail", f"No reply from {URL}", "ollama serve")),
        ("a", AssistFailed("bad_reply", "HTTP 502"), ("fail", f"Bad reply from {URL}: HTTP 502", "")),
    ],
)
def test_ollama(model, found, expected):
    assert check_ollama(Config(model=model), found) == Check("Ollama", *expected)


def test_asks_a_site_only_when_the_ten_minutes_are_over(home, monkeypatch):
    asked = []

    def get(self: Fetcher, url: str, *_: object) -> FetchFailed:
        asked.append(url)
        return FetchFailed("unreachable", "No route")

    monkeypatch.setattr(Fetcher, "get", get)
    run(home)
    assert asked == []
    later = {c.name: c for c in doctor.run(home / "config", home / "data", lambda: NOW + timedelta(minutes=10))}
    assert sorted(asked) == sorted(site.url for site in SITES)
    assert later["Lobsters"].detail == "No route"
