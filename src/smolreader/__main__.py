import os
import sys


def main() -> None:
    """With no arguments, the app opens without Typer, which takes 0.1 s to load. Shell completion has no arguments too,
    and Typer must answer it.
    """
    if len(sys.argv) == 1 and "_SMOLREADER_COMPLETE" not in os.environ:
        from smolreader.tui.app import start

        start()
    else:
        from smolreader.cli import app

        app(prog_name="smolreader")


if __name__ == "__main__":
    main()
