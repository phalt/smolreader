import json
from datetime import UTC, datetime
from typing import Annotated

import typer
from rich.cells import cell_len, set_cell_size

from smolreader import __version__, doctor, labels, lists, paths
from smolreader.adding import NotFound
from smolreader.api import ConfigError, Reader, SitesError
from smolreader.assist import AssistFailed, with_tags_of
from smolreader.model import Article, NoArticle, Story
from smolreader.rank import posted_at
from smolreader.urls import is_web_url

MARKS = {"ok": "✓", "unset": "-", "fail": "✗"}

app = typer.Typer()


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"smolreader {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    context: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", callback=_print_version, is_eager=True, help="Show the version and exit."),
    ] = False,
) -> None:
    """Read the sites you follow in the terminal."""
    if context.invoked_subcommand is not None:
        return
    from smolreader.tui.app import run  # Slow to import, and the other commands do not need it.

    try:
        reader = Reader()
    except SitesError as error:
        raise _fail(str(error)) from error
    run(reader)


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
    rows = [
        (lists.tags(story, sites.values()), labels.age(posted_at(story), reader.now()), story.sightings[0].title)
        for story in stories
    ]
    width = max((len(tags) for tags, _, _ in rows), default=0)
    for tags, age, title in rows:
        typer.echo(f"{tags:{width}}  {age:>4}  {title}")


@app.command()
def add(url: Annotated[str, typer.Argument(help="The address of the site or its feed.", show_default=False)]) -> None:
    """Follow a site."""
    try:
        reader = Reader()
        found = reader.discover(url)
        if isinstance(found, NotFound):
            raise _fail(found.message)
        typer.echo(f"Name  {found.site.name}\nTag   {found.site.tag}\nFeed  {found.site.url}\n")
        typer.echo("\n".join(found.titles or ["No articles"]))
        if found.others:
            typer.echo("\n" + "\n".join(["Other feeds", *found.others]))
        if typer.confirm("\nAdd?", default=True):
            typer.echo(f"Added: {reader.add(found, found.site.name, found.site.tag).name}")
    except (SitesError, OSError) as error:
        raise _fail(str(error)) from error


@app.command()
def save(
    url: Annotated[str, typer.Argument(help="The address of the article.", show_default=False)],
    summary: Annotated[bool, typer.Option("--summary", help="Get a summary and tags from Ollama first.")] = False,
) -> None:
    """Save an article in your vault."""
    if not is_web_url(url):
        raise _fail(f"Not a web address: {url}")
    try:
        reader = Reader()
        if summary:
            reader.ollama()  # With no model, stop before the page request.
        found = reader.read(url)
        if isinstance(found, NoArticle):
            raise _fail(f"{labels.NO_ARTICLE[found.reason]}: {url}")
        problem = _summarise(reader, found) if summary else None
        typer.echo(reader.save(found.key))
    except (SitesError, ConfigError, OSError) as error:
        raise _fail(str(error)) from error
    if problem:
        raise _fail(problem)


@app.command("doctor")
def check_all() -> None:
    """Check the settings, the sites and Ollama."""
    checks = tuple(doctor.run(paths.config_dir(), paths.data_dir(), lambda: datetime.now(UTC)))
    width = max(cell_len(check.name) for check in checks)
    for check in checks:
        typer.echo(f"{MARKS[check.status]} {set_cell_size(check.name, width)}  {check.detail}")
        if check.fix:
            typer.echo(f"{'':{width + 4}}{check.fix}")
    if any(check.status == "fail" for check in checks):
        raise typer.Exit(1)


def _summarise(reader: Reader, article: Article) -> str | None:
    call = reader.assist_call(article)
    result = call.run()
    if isinstance(result, AssistFailed):
        return labels.no_summary(result.reason, result.detail, call.ollama.model, call.ollama.base_url)
    draft = reader.drafts.load(article.key)
    reader.drafts.save_assist(article.key, with_tags_of(result, draft.assist if draft else None))
    return None


def _fail(message: str) -> typer.Exit:
    typer.echo(message, err=True)
    return typer.Exit(1)


def _story_json(story: Story) -> dict[str, object]:
    return {
        "title": story.sightings[0].title,
        "url": story.sightings[0].url,
        "posted_at": posted_at(story).isoformat(),
        "sites": [{"id": s.site_id, "rank": s.rank, "discussion_url": s.discussion_url} for s in story.sightings],
    }
