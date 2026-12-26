import os
import subprocess
import sys
from pathlib import Path

from tests.demo import write_home

FIRST_LIST = """
import sys
from smolreader import __main__
from smolreader.api import Reader
from smolreader.lists import ALL
from smolreader.tui.app import ReaderApp

app = ReaderApp(Reader())
print(len(app.reader.listing(ALL).entries), *sys.modules)
"""


def python(*args: str, **env: str) -> str:
    result = subprocess.run(
        [sys.executable, *args], capture_output=True, text=True, check=True, env={**os.environ, **env}
    )
    return result.stdout


def test_version_flag_prints_the_name_and_version():
    assert python("-m", "smolreader", "--version") == "smolreader 0.0.0\n"


def test_the_shell_completes_a_command():
    """The shell calls the command with no arguments, and that must not open the app."""
    env = {"_SMOLREADER_COMPLETE": "complete_bash", "COMP_WORDS": "smolreader do", "COMP_CWORD": "1"}
    assert python("-m", "smolreader", **env) == "doctor\n"


def test_the_first_list_does_not_load_a_slow_library(tmp_path: Path):
    """They took 0.2 s of the start (D26)."""
    write_home(tmp_path / ".config/smolreader", tmp_path / ".local/share/smolreader")
    number, *modules = python("-c", FIRST_LIST, HOME=str(tmp_path)).split()
    assert int(number) == 11
    slow = {"feedparser", "httpx", "importlib.metadata", "jinja2", "markdown_it", "pydantic", "tomlkit", "typer"}
    assert not slow & set(modules)
