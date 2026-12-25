import json
from datetime import datetime
from typing import Annotated

import typer

from smolreader import __version__
from smolreader.api import ConfigError, Reader, SitesError
from smolreader.model import NoArticle, Site, Story
from smolreader.rank import posted_at
from smolreader.urls import is_web_url

app = typer.Typer()

_NO_ARTICLE = {
    "unreachable": "No reply",
    "blocked": "Blocked",
    "too_big": "Page too big",
    "not_html": "Not a web page",
    "unreadable": "Cannot read the page",
    "too_little_text": "No article text",
}


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"smolreader {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_print_version, is_eager=True, help="Show the version and exit."),
    ] = False,
) -> None:
    """Read the sites you follow in the terminal."""


@app.command("list")
def list_stories(
    site: Annotated[str | None, typer.Option(help="Show one site, by its ID in sites.toml.")] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Print JSON.")] = False,
) -> None:
    """Print the stories from your sites."""
    try:
        reader = Reader()
    except SitesError as error:
        raise _fail(str(error)) from error
    if not reader.sites:
        raise _fail(f"No sites in {reader.sites_path}")
    sites = {found.id: found for found in reader.sites}
    if site is not None and site not in sites:
        raise _fail(f"No site {site!r}. Sites: {', '.join(sites)}")
    reader.refresh()
    for site_id, error in reader.errors().items():
        typer.echo(f"! {sites[site_id].name}: {error}", err=True)
    stories = reader.all_stories() if site is None else reader.site_stories(site)
    if as_json:
        typer.echo(json.dumps([_story_json(story) for story in stories], ensure_ascii=False, indent=2))
        return
    rows = [(_tags(story, sites), _age(posted_at(story), reader.now()), story.sightings[0].title) for story in stories]
    width = max((len(tags) for tags, _, _ in rows), default=0)
    for tags, age, title in rows:
        typer.echo(f"{tags:{width}}  {age:>4}  {title}")


@app.command()
def save(url: Annotated[str, typer.Argument(help="The address of the article.", show_default=False)]) -> None:
    """Save an article in your vault."""
    if not is_web_url(url):
        raise _fail(f"Not a web address: {url}")
    try:
        reader = Reader()
        found = reader.read(url)
        if isinstance(found, NoArticle):
            raise _fail(f"{_NO_ARTICLE[found.reason]}: {url}")
        typer.echo(reader.save(found.key))
    except (SitesError, ConfigError, OSError) as error:
        raise _fail(str(error)) from error


def _fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(1)


def _tags(story: Story, sites: dict[str, Site]) -> str:
    return " ".join(site.tag for site in sites.values() if any(s.site_id == site.id for s in story.sightings))


def _age(then: datetime, now: datetime) -> str:
    hours = int((now - then).total_seconds() // 3600)
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d" if hours < 24 * 365 else f"{hours // (24 * 365)}y"


def _story_json(story: Story) -> dict[str, object]:
    return {
        "title": story.sightings[0].title,
        "url": story.sightings[0].url,
        "posted_at": posted_at(story).isoformat(),
        "sites": [{"id": s.site_id, "rank": s.rank, "discussion_url": s.discussion_url} for s in story.sightings],
    }
