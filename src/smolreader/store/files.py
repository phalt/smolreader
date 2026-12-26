"""Writes that a crash cannot break."""

import json
import os
import re
import shutil
import tempfile
from contextlib import suppress
from pathlib import Path

_TEMPORARY = re.compile(r"\.(.+)\.[a-z0-9_]{8}")
"""`tempfile` adds the last 8 characters. `.note.md.swp` is not ours: an editor made it."""


def write_atomic(path: Path, data: bytes) -> None:
    """The file has the old bytes or the new bytes, never a part of them. A link stays a link."""
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        with suppress(FileNotFoundError):
            shutil.copymode(path, name)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def left_from(name: str) -> str | None:
    """The file that a crash stopped, when `name` is the temporary file that `write_atomic` made for it."""
    found = _TEMPORARY.fullmatch(name)
    return found[1] if found else None


def append_json_line(path: Path, record: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False).encode() + b"\n"
    with path.open("a+b") as file:
        if file.seek(0, os.SEEK_END):
            file.seek(-1, os.SEEK_END)
            if file.read(1) != b"\n":
                line = b"\n" + line  # A crash cut the last line. Do not join this one to it.
        file.write(line)
        file.flush()
        os.fsync(file.fileno())


def read_json_lines(path: Path) -> list[dict[str, object]]:
    """Skips each line that a crash cut. A missing file has no lines."""
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return []
    records = []
    for line in content.split(b"\n"):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records
