import pytest

from smolreader.config.sites import SitesError, load_sites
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
