from dataclasses import replace

import pytest

from smolreader.config.sites import SitesError, append_site, load_sites
from smolreader.model import Site

GOOD = """
[[site]]
id = "hn"
name = "Hacker News"
tag = "HN"
url = "https://news.ycombinator.com/rss"

[[site]]
id = "paul-writes"
name = "Paul Writes"
tag = "PW"
url = "https://paulwrites.software/feed.xml"
limit = 5
"""


def test_reads_the_sites_in_order(tmp_path):
    (tmp_path / "sites.toml").write_text(GOOD)
    assert load_sites(tmp_path) == (
        Site("hn", "Hacker News", "HN", "https://news.ycombinator.com/rss", 30),
        Site("paul-writes", "Paul Writes", "PW", "https://paulwrites.software/feed.xml", 5),
    )


def test_a_missing_file_has_no_sites(tmp_path):
    assert load_sites(tmp_path) == ()


@pytest.mark.parametrize(
    ("old", "new", "error"),
    [
        ('id = "paul-writes"', 'id = "hn"', "site 2: id 'hn' is already in use"),
        ('id = "hn"', 'id = "../hn"', "site 1: id '../hn' can have only"),
        ('tag = "PW"', 'tag = "PAUL"', "site 2: tag 'PAUL' has more than 3"),
        ('tag = "PW"\n', "", "site 2: tag is missing"),
        ('name = "Hacker News"', "name = 3", "site 1: name must be text"),
        ("limit = 5", "limit = 0", "site 2: limit must be"),
        ("limit = 5", "limits = 5", "site 2: unknown key 'limits'"),
        ("https://news", "file://news", "site 1: url 'file://news.ycombinator.com/rss' is not"),
        ("[[site]]", "[[sites]]", "unknown key 'sites'"),
        ('"Hacker News"', '"Hacker News', "sites.toml"),
    ],
)
def test_an_error_names_the_site_and_the_key(tmp_path, old, new, error):
    (tmp_path / "sites.toml").write_text(GOOD.replace(old, new))
    with pytest.raises(SitesError) as raised:
        load_sites(tmp_path)
    assert error in str(raised.value)


NEW = Site("new", 'A "new" [red]blog[/red] \\ ü', "日", "https://new.example/feed?a=b&c", 30)


@pytest.mark.parametrize("end", ["", "\n", "\n\n", "\n# The end", "\r\n"])
def test_a_new_site_goes_after_what_you_wrote(tmp_path, end):
    before = ("# Mine\n" + GOOD.strip() + "   # A comment" + end).encode()
    (tmp_path / "sites.toml").write_bytes(before)
    sites = load_sites(tmp_path)
    append_site(tmp_path, NEW)
    assert (tmp_path / "sites.toml").read_bytes().startswith(before)
    assert load_sites(tmp_path) == (*sites, NEW)


def test_the_first_site_makes_the_file(tmp_path):
    append_site(tmp_path / "no" / "folder", replace(NEW, name="New", tag="N"))
    text = (tmp_path / "no" / "folder" / "sites.toml").read_text()
    assert text == '[[site]]\nid = "new"\nname = "New"\ntag = "N"\nurl = "https://new.example/feed?a=b&c"\n'


def test_a_link_to_the_file_stays_a_link(tmp_path):
    real = tmp_path / "dotfiles" / "sites.toml"
    real.parent.mkdir()
    real.write_text(GOOD)
    (tmp_path / "sites.toml").symlink_to(real)
    append_site(tmp_path, NEW)
    assert (tmp_path / "sites.toml").is_symlink()
    assert NEW in load_sites(real.parent)


@pytest.mark.parametrize(
    ("content", "error"),
    [
        ('site = [{id = "a", name = "A", tag = "A", url = "https://a.example"}]\n', "write each site as [[site]]"),
        ("site = []", "write each site as [[site]]"),
        (GOOD.replace('"HN"', '"HN'), "sites.toml"),
        (GOOD.replace("https://paulwrites.software/feed.xml", "http://www.new.example/feed/?c&a=b"), "Already added"),
        ("[[site]]\n", "site 1: id is missing"),
    ],
)
def test_a_file_that_cannot_take_the_site_does_not_change(tmp_path, content, error):
    (tmp_path / "sites.toml").write_text(content)
    with pytest.raises(SitesError) as raised:
        append_site(tmp_path, NEW)
    assert error in str(raised.value)
    assert (tmp_path / "sites.toml").read_text() == content
    assert [path.name for path in tmp_path.iterdir()] == ["sites.toml"]


def test_a_place_that_the_app_cannot_write_in_is_an_error_for_the_person(tmp_path):
    (tmp_path / "config").write_text("A file, not a folder")
    with pytest.raises(SitesError):
        append_site(tmp_path / "config", NEW)
