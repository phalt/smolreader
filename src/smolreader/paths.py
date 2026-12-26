from pathlib import Path


def config_dir() -> Path:
    return Path.home() / ".config" / "smolreader"


def data_dir() -> Path:
    return Path.home() / ".local" / "share" / "smolreader"


def with_tilde(path: Path) -> str:
    """How a person writes the path."""
    home = Path.home()
    return str(Path("~") / path.relative_to(home)) if path.is_relative_to(home) else str(path)
