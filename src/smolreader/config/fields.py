"""Typed reads from a TOML table. From smolscribe `store/fields.py` at 46ad055."""

from collections.abc import Mapping
from typing import cast


class FormatError(ValueError):
    def __init__(self, where: str, message: str) -> None:
        super().__init__(f"{where}: {message}")
        self.where = where


class Fields:
    def __init__(self, data: object, where: str) -> None:
        if not isinstance(data, Mapping):
            raise FormatError(where, f"expected a table or object, got {type(data).__name__}")
        self._data = cast(Mapping[str, object], data)
        self._where = where
        self._seen: set[str] = set()

    @property
    def where(self) -> str:
        return self._where

    def _get(self, key: str) -> object:
        self._seen.add(key)
        return self._data.get(key)

    def _error(self, key: str, message: str) -> FormatError:
        return FormatError(self._where, f"{key!r} {message}")

    def opt_text(self, key: str) -> str | None:
        value = self._get(key)
        if value is None or isinstance(value, str):
            return value
        raise self._error(key, f"must be a string, got {type(value).__name__}")

    def opt_choice[T: str](self, key: str, options: tuple[T, ...], default: T) -> T:
        value = self.opt_text(key)
        if value is None:
            return default
        for option in options:
            if value == option:
                return option
        raise self._error(key, f"must be one of {', '.join(options)}, got {value!r}")

    def opt_table(self, key: str) -> Fields | None:
        value = self._get(key)
        return None if value is None else Fields(value, f"{self._where} [{key}]")

    def text_list(self, key: str) -> list[str]:
        value = self._get(key)
        if value is None:
            raise self._error(key, "is missing")
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise self._error(key, "must be a list of strings")
        return cast(list[str], value)

    def flag(self, key: str, default: bool) -> bool:
        value = self._get(key)
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        raise self._error(key, f"must be true or false, got {type(value).__name__}")

    def count(self, key: str, default: int) -> int:
        value = self._get(key)
        if value is None:
            return default
        if type(value) is int and value > 0:
            return value
        raise self._error(key, f"must be a whole number above 0, got {value!r}")

    def done(self) -> None:
        unknown = sorted(set(self._data) - self._seen)
        if unknown:
            raise FormatError(self._where, f"unknown keys: {', '.join(unknown)}")
