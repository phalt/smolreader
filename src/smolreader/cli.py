from typing import Annotated

import typer

from smolreader import __version__

app = typer.Typer()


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
