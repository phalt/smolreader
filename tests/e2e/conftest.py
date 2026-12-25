import shutil
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

from tests.e2e.sites import Web, make_home, serve


@pytest.fixture
def web() -> Generator[Web]:
    with serve() as web:
        yield web


@pytest.fixture
def home(web: Web) -> Generator[Path]:
    """In /tmp and not in pytest's deep folder, so its paths are as long as the paths of a real home."""
    path = Path(tempfile.mkdtemp(prefix="home-", dir="/tmp")) / "paul"
    path.mkdir()
    make_home(path, web)
    yield path
    shutil.rmtree(path.parent)
