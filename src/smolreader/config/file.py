import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from smolreader.assist import Ollama
from smolreader.config.fields import Fields, FormatError
from smolreader.config.mascot import MascotConfig, read_mascot
from smolreader.config.themes import DEFAULT_THEME
from smolreader.urls import is_web_url

DEFAULT_FOLDER = "Reading"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_NUM_CTX = 32768


class ConfigError(Exception):
    """You must change a file or a folder. The message is one line."""


@dataclass(frozen=True)
class Config:
    """You can read without a vault, but not save. `theme` is a name that `load_themes` may not have."""

    vault: Path | None = None
    folder: str = DEFAULT_FOLDER
    theme: str = DEFAULT_THEME
    mascot: MascotConfig = MascotConfig()
    model: str | None = None
    ollama_url: str = DEFAULT_OLLAMA_URL
    num_ctx: int = DEFAULT_NUM_CTX

    @property
    def ollama(self) -> Ollama | None:
        return Ollama(self.ollama_url, self.model, self.num_ctx) if self.model else None


def config_path(config_dir: Path) -> Path:
    return config_dir / "config.toml"


def load(config_dir: Path) -> Config:
    """No file gives the defaults."""
    path = config_path(config_dir)
    return parse(read(path), path)


def read(path: Path) -> str:
    """The text with its own line ends. No file is an empty text."""
    try:
        return path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return ""
    except (OSError, ValueError) as error:
        raise ConfigError(f"Cannot read {path}: {error}") from None


def parse(text: str, path: Path) -> Config:
    """`path` is for the message."""
    try:
        return _config(Fields(tomllib.loads(text), str(path)))
    except FormatError as error:
        raise ConfigError(str(error)) from None
    except ValueError as error:
        raise ConfigError(f"Cannot read {path}: {error}") from None


def _config(fields: Fields) -> Config:
    vault, folder, theme = (_filled(fields, key) for key in ("vault", "folder", "theme"))
    mascot = read_mascot(fields.opt_table("mascot"))
    model, ollama_url, num_ctx = _ollama(fields.opt_table("ollama") or Fields({}, fields.where))
    fields.done()
    return Config(
        vault=None if vault is None else to_vault(vault),
        folder=DEFAULT_FOLDER if folder is None else to_folder(folder),
        theme=theme or DEFAULT_THEME,
        mascot=mascot,
        model=model,
        ollama_url=ollama_url,
        num_ctx=num_ctx,
    )


def _ollama(fields: Fields) -> tuple[str | None, str, int]:
    model, url = _filled(fields, "model"), _filled(fields, "url") or DEFAULT_OLLAMA_URL
    num_ctx = fields.count("num_ctx", DEFAULT_NUM_CTX)
    fields.done()
    if not is_web_url(url):
        raise FormatError(fields.where, f"'url' must be an http or https address, got {url!r}")
    return model, url, num_ctx


def _filled(fields: Fields, key: str) -> str | None:
    value = fields.opt_text(key)
    if value == "":
        raise FormatError(fields.where, f"{key!r} must not be empty")
    return value


def to_vault(value: str) -> Path:
    try:
        vault = Path(value).expanduser()
    except RuntimeError:
        vault = Path(value)
    if not vault.is_absolute():
        raise ConfigError(f"vault must be a full path: {value}")
    return vault


def to_folder(value: str) -> str:
    folder = PurePosixPath(value)
    if folder.is_absolute() or ".." in folder.parts:
        raise ConfigError(f"folder must be inside the vault: {value}")
    return str(folder)
