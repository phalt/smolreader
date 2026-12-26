import os

import pytest

from smolreader.store.files import append_json_line, read_json_lines, write_atomic


def test_write_replaces_the_file_and_leaves_no_other_file(tmp_path):
    path = tmp_path / "new folder" / "site.json"
    write_atomic(path, b"old")
    write_atomic(path, b"new")
    assert path.read_bytes() == b"new"
    assert list(path.parent.iterdir()) == [path]


def test_write_keeps_who_can_read_the_file(tmp_path):
    path = tmp_path / "sites.toml"
    path.write_bytes(b"old")
    path.chmod(0o644)
    write_atomic(path, b"new")
    assert path.stat().st_mode & 0o777 == 0o644


def test_a_failed_write_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "site.json"
    write_atomic(path, b"old")

    def fail(*_: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError):
        write_atomic(path, b"new")
    assert path.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [path]


def test_reads_the_lines_in_order(tmp_path):
    path = tmp_path / "data" / "events.jsonl"
    assert read_json_lines(path) == []
    append_json_line(path, {"title": "日本\nline"})
    append_json_line(path, {"n": 2})
    assert read_json_lines(path) == [{"title": "日本\nline"}, {"n": 2}]


def test_a_cut_at_any_byte_loses_only_the_last_line(tmp_path):
    path = tmp_path / "events.jsonl"
    append_json_line(path, {"n": 1})
    first = len(path.read_bytes())
    append_json_line(path, {"title": "日本"})
    content = path.read_bytes()
    for cut in range(first, len(content) - 1):
        path.write_bytes(content[:cut])
        append_json_line(path, {"n": 3})
        assert read_json_lines(path) == [{"n": 1}, {"n": 3}], f"cut at byte {cut}"
