"""Writes the settings that you change in the app. The rest of `config.toml` stays as you wrote it."""

from collections.abc import Mapping
from dataclasses import fields
from itertools import takewhile
from operator import attrgetter
from pathlib import Path

import tomlkit
from tomlkit import TOMLDocument
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import AoT, Item, Table

from smolreader.config.file import Config, ConfigError, config_path, parse, read
from smolreader.config.mascot import MascotConfig
from smolreader.paths import with_tilde
from smolreader.store.files import write_atomic

KEYS = {
    "vault": "vault",
    "folder": "folder",
    "theme": "theme",
    "model": "ollama.model",
    "ollama_url": "ollama.url",
    "num_ctx": "ollama.num_ctx",
    **{f"mascot.{f.name}": f"mascot.{f.name}" for f in fields(MascotConfig)},
}
"""Where each value of `Config` is in the file."""


def write_config(config_dir: Path, before: Config, after: Config) -> None:
    """Writes what differs between the two. When this raises ConfigError, the file did not change."""
    path = config_path(config_dir)
    changes = {key: _value(after, name) for name, key in KEYS.items() if _value(after, name) != _value(before, name)}
    old = read(path)
    parse(old, path)
    try:
        new = _edited(old, changes)
    except TOMLKitError as error:
        raise ConfigError(f"Cannot change {path}: {error}") from None
    parse(new, path)
    if new == old:
        return
    try:
        write_atomic(path.resolve(), new.encode())  # The file can be a link to a file in another folder.
    except OSError as error:
        raise ConfigError(f"Cannot write {path}: {error}") from None


def _value(config: Config, name: str) -> object:
    value = attrgetter(name)(config)
    return with_tilde(value) if isinstance(value, Path) else value


def _edited(text: str, changes: Mapping[str, object]) -> str:
    """A value of None removes its key."""
    document = tomlkit.parse(text)
    top: dict[str, object] = {}
    tables: dict[str, dict[str, object]] = {}
    for name, value in changes.items():
        table_name, _, key = name.rpartition(".")
        table = document.get(table_name) if table_name else document
        if table is None:
            if value is not None:
                tables.setdefault(table_name, {})[key] = value
        elif value is None:
            table.pop(key, None)
        elif key in table:
            table[key] = value
        elif last := _last_key(table):
            last.trivia.trail = (last.trivia.trail or "\n") + tomlkit.dumps({key: value})
        elif table is document:
            top[key] = value
        else:
            table[key] = value
    return "\n".join(part for part in map(tomlkit.dumps, (top, document, tables)) if part)


def _last_key(table: object) -> Item | None:
    """A new key goes after this one. tomlkit itself puts it lower, after the comment that is above the next table."""
    if isinstance(table, TOMLDocument):
        body = table.body
    elif isinstance(table, Table) and not table.is_super_table():
        body = table.value.body
    else:
        return None  # An inline table or `mascot.body = "cat"`. No comment can be in between.
    keys = [item for key, item in takewhile(lambda pair: not isinstance(pair[1], Table | AoT), body) if key]
    return keys[-1] if keys else None
