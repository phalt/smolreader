"""Reads `sites.toml`, which people edit by hand, and adds a site to it. Each error names the site and the key."""

import re
from collections.abc import Iterable
from pathlib import Path

import tomlkit
from tomlkit.exceptions import TOMLKitError

from smolreader.model import Site
from smolreader.store.files import write_atomic
from smolreader.text import clean_line
from smolreader.urls import is_web_url, url_key

DEFAULT_LIMIT = 30
MAX_TAG = 3
_KEYS = {"id", "name", "tag", "url", "limit"}
_ID = re.compile(r"[a-z0-9][a-z0-9-]*")


class SitesError(Exception):
    """The message is for the person who edits the file."""


def sites_path(config_dir: Path) -> Path:
    return config_dir / "sites.toml"


def load_sites(config_dir: Path) -> tuple[Site, ...]:
    path = sites_path(config_dir)
    return _sites(_read(path), path)


def with_feed(sites: Iterable[Site], url: str) -> Site | None:
    return next((site for site in sites if url_key(site.url) == url_key(url)), None)


def append_site(config_dir: Path, site: Site) -> None:
    """Keeps every byte that is in the file. The new entry has no limit, so the site must have the default one. When
    this raises SitesError, the file did not change.
    """
    path = sites_path(config_dir)
    new = tomlkit.dumps({"site": [{"id": site.id, "name": site.name, "tag": site.tag, "url": site.url}]})
    try:
        old = _read(path)
        if same := with_feed(_sites(old, path), site.url):
            raise SitesError(f"Already added: {same.name}")
        gap = b"" if not old else b"\n" if old.endswith(b"\n") else b"\n\n"
        data = old + gap + new.encode()
        try:
            _sites(data, path)
        except SitesError as error:
            raise SitesError(f"{path}: write each site as [[site]]") from error
        write_atomic(path.resolve(), data)  # The file can be a link to a file in another folder.
    except OSError as error:
        raise SitesError(str(error)) from error


def _read(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return b""


def _sites(content: bytes, path: Path) -> tuple[Site, ...]:
    try:
        data = tomlkit.parse(content.decode("utf-8")).unwrap()
    except (TOMLKitError, UnicodeDecodeError) as error:
        raise SitesError(f"{path}: {error}") from error
    if unknown := sorted(data.keys() - {"site"}):
        raise SitesError(f"{path}: unknown key {unknown[0]!r}. Start each site with [[site]].")
    entries = data.get("site", [])
    if not isinstance(entries, list):
        raise SitesError(f"{path}: write [[site]], not [site]")
    sites: list[Site] = []
    for number, entry in enumerate(entries, start=1):
        try:
            site = _site(entry)
            if any(site.id == other.id for other in sites):
                raise ValueError(f"id {site.id!r} is already in use")
        except ValueError as error:
            raise SitesError(f"{path}: site {number}: {error}") from error
        sites.append(site)
    return tuple(sites)


def _site(entry: object) -> Site:
    if not isinstance(entry, dict):
        raise ValueError("write [[site]] with one key on each line")
    if unknown := sorted(entry.keys() - _KEYS):
        raise ValueError(f"unknown key {unknown[0]!r}")
    site_id, name, tag, url = (_text(entry, key) for key in ("id", "name", "tag", "url"))
    if not _ID.fullmatch(site_id):
        raise ValueError(f"id {site_id!r} can have only a-z, 0-9 and -")
    if len(tag) > MAX_TAG:
        raise ValueError(f"tag {tag!r} has more than {MAX_TAG} characters")
    if not is_web_url(url):
        raise ValueError(f"url {url!r} is not an http or https address")
    limit = entry.get("limit", DEFAULT_LIMIT)
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a whole number from 1")
    return Site(id=site_id, name=name, tag=tag, url=url, limit=limit)


def _text(entry: dict[str, object], key: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not (text := clean_line(value)):
        raise ValueError(f"{key} is missing" if value is None else f"{key} must be text")
    return text
