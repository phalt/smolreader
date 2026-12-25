"""Reads `config.toml`."""

import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

DEFAULT_FOLDER = "Reading"


class ConfigError(Exception):
    """You must change a file or a folder. The message is one line."""


@dataclass(frozen=True)
class Config:
    """Saved articles go to `folder` in `vault`."""

    vault: Path
    folder: str = DEFAULT_FOLDER


def load(config_dir: Path) -> Config:
    path = config_dir / "config.toml"
    try:
        values = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"No config file: {path}") from None
    except (OSError, ValueError) as error:
        raise ConfigError(f"Cannot read {path}: {error}") from None
    if unknown := sorted(values.keys() - {"vault", "folder"}):
        raise ConfigError(f"Unknown key in {path}: {', '.join(unknown)}")
    if "vault" not in values:
        raise ConfigError(f"No vault in {path}")
    for name, value in values.items():
        if not isinstance(value, str) or not value:
            raise ConfigError(f"{name} must be text in {path}")
    return Config(_vault(values["vault"]), _folder(values.get("folder", DEFAULT_FOLDER)))


def _vault(value: str) -> Path:
    try:
        vault = Path(value).expanduser()
    except RuntimeError:
        vault = Path(value)
    if not vault.is_absolute():
        raise ConfigError(f"vault must be a full path: {value}")
    return vault


def _folder(value: str) -> str:
    folder = PurePosixPath(value)
    if folder.is_absolute() or ".." in folder.parts:
        raise ConfigError(f"folder must be inside the vault: {value}")
    return value
