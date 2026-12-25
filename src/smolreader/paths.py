from pathlib import Path


def config_dir() -> Path:
    return Path.home() / ".config" / "smolreader"


def data_dir() -> Path:
    return Path.home() / ".local" / "share" / "smolreader"
