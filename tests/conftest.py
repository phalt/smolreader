from collections.abc import Generator

import pytest

from tests.ollama import FakeOllama, fake_ollama


@pytest.fixture
def ollama() -> Generator[FakeOllama]:
    with fake_ollama() as fake:
        yield fake
