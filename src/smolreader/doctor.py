"""Finds what is wrong with the settings, the sites and Ollama. `Check` is from smolscribe `model.py` at 46ad055."""

import os
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from smolreader import labels
from smolreader.api import ConfigError, Reader, SitesError
from smolreader.assist import AssistFailed, find_model, list_models
from smolreader.config import FormatError, Palette, load_themes
from smolreader.config.file import Config, config_path, load
from smolreader.config.sites import sites_path
from smolreader.model import Site
from smolreader.paths import with_tilde
from smolreader.store.snapshots import Snapshot, SnapshotStore

SETTINGS = "Press c in smolreader"


@dataclass(frozen=True)
class Check:
    """`unset` is something that you did not set up. It is not wrong."""

    name: str
    status: Literal["ok", "unset", "fail"]
    detail: str
    fix: str = ""


def run(config_dir: Path, data_dir: Path, now: Callable[[], datetime]) -> Iterator[Check]:
    path = config_path(config_dir)
    try:
        config = load(config_dir)
    except ConfigError as error:
        config = None
        yield Check("Config", "fail", str(error), f"Edit {with_tilde(path)}")
    else:
        yield Check("Config", "ok", with_tilde(path)) if path.exists() else Check("Config", "unset", "No file")
        yield check_theme(config.theme, *load_themes(config_dir / "themes"))
        yield check_vault(config.vault, _folder_problem(config))
    yield from _sites(config_dir, data_dir, now)
    if config:
        yield check_ollama(config, list_models(config.ollama_url) if config.model else ())


def _sites(config_dir: Path, data_dir: Path, now: Callable[[], datetime]) -> Iterator[Check]:
    path = with_tilde(sites_path(config_dir))
    try:
        reader = Reader(config_dir, data_dir, now)
        reader.refresh()
    except SitesError as error:
        yield Check("Sites", "fail", str(error), f"Edit {path}")
    except OSError as error:
        yield Check("Sites", "fail", str(error))
    else:
        if not reader.sites:
            yield Check("Sites", "unset", "None", "Press a in smolreader")
        snapshots = SnapshotStore(data_dir)
        for site in reader.sites:
            yield check_site(site, snapshots.read(site.id), path)


def check_theme(name: str, themes: dict[str, Palette], errors: dict[str, FormatError]) -> Check:
    if name in themes:
        return Check("Theme", "ok", themes[name].label)
    if name in errors:
        return Check("Theme", "fail", str(errors[name]), f"Edit {with_tilde(Path(errors[name].where))}")
    return Check("Theme", "fail", f"No theme {name}", SETTINGS)


def check_vault(vault: Path | None, problem: str | None) -> Check:
    if vault is None:
        return Check("Vault", "unset", "None", SETTINGS)
    if problem:
        return Check("Vault", "fail", problem, SETTINGS)
    return Check("Vault", "ok", with_tilde(vault))


def _folder_problem(config: Config) -> str | None:
    """A save makes the folders that are missing in the vault. This never writes, so it only asks the system."""
    if config.vault is None:
        return None
    folder = config.vault / config.folder
    while folder != config.vault and not folder.exists():
        folder = folder.parent
    for path in dict.fromkeys((config.vault, folder)):
        if not path.is_dir():
            return f"Not a folder: {with_tilde(path)}"
        try:
            os.listdir(path)  # macOS can refuse this when `os.access` says yes.
        except OSError:
            return f"Cannot read {with_tilde(path)}"
        if not os.access(path, os.W_OK | os.X_OK):
            return f"Cannot write in {with_tilde(path)}"
    return None


def check_site(site: Site, snapshot: Snapshot, sites_file: str) -> Check:
    if snapshot.error:
        return Check(site.name, "fail", snapshot.error, f"Check {site.url} in {sites_file}")
    count = len(snapshot.live)
    return Check(site.name, "ok", f"{count} article{'' if count == 1 else 's'}")


def check_ollama(config: Config, found: Collection[str] | AssistFailed) -> Check:
    model, url = config.model, config.ollama_url
    if model is None:
        return Check("Ollama", "unset", "No model", SETTINGS)
    if isinstance(found, AssistFailed):
        fix = "ollama serve" if found.reason == "unreachable" else ""
        return Check("Ollama", "fail", labels.no_models(found.reason, found.detail, url), fix)
    if not find_model(model, found):
        return Check("Ollama", "fail", labels.no_summary("no_model", "", model, url), f"ollama pull {model}")
    return Check("Ollama", "ok", model)
