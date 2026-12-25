from datetime import date
from typing import Annotated, NoReturn

import typer

from smolreader import __version__, api, paths
from smolreader.config.file import ConfigError, load
from smolreader.fetch import Fetcher
from smolreader.model import NoArticle
from smolreader.urls import is_web_url

app = typer.Typer()

_NO_ARTICLE = {
    "unreachable": "No reply",
    "blocked": "Blocked",
    "too_big": "Page too big",
    "not_html": "Not a web page",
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


@app.command()
def save(url: Annotated[str, typer.Argument(help="The address of the article.", show_default=False)]) -> None:
    """Save an article in your vault."""
    if not is_web_url(url):
        _fail(f"Not a web address: {url}")
    try:
        config = load(paths.config_dir())
        with Fetcher() as fetcher:
            article = api.read_article(url, fetcher=fetcher, data_dir=paths.data_dir())
        if isinstance(article, NoArticle):
            _fail(f"{_NO_ARTICLE[article.reason]}: {url}")
        path = api.save_article(
            article.key,
            data_dir=paths.data_dir(),
            config=config,
            template_dir=paths.config_dir() / "templates",
            today=date.today(),
        )
    except (ConfigError, OSError) as error:
        _fail(str(error))
    typer.echo(path)


def _fail(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(1)
