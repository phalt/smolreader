from pathlib import Path

from tests.e2e.sites import Web, environment
from tests.e2e.terminal import Terminal
from tests.ollama import MODEL, FakeOllama, installed, use_ollama


def doctor(home: Path) -> tuple[list[str], int]:
    with Terminal(home, (120, 30), ("doctor",), environment(home)) as term:
        code = term.process.wait(15)
        term.settle(0.3, 2)
        return [line for line in term.lines() if line], code


def test_a_good_home(home: Path, web: Web, ollama: FakeOllama):
    use_ollama(home / ".config/smolreader", ollama.url)
    good = [
        "✓ Config       ~/.config/smolreader/config.toml",
        "✓ Theme        Catppuccin Mocha",
        "✓ Vault        ~/Documents/Obsidian Vaults/My Vault",
        "✓ Hacker News  5 articles",
        "✓ Lobsters     5 articles",
        "✓ Bubbles      5 articles",
        "✓ Paul Writes  1 article",
        f"✓ Ollama       {MODEL}",
    ]
    assert doctor(home) == (good, 0)
    assert doctor(home) == (good, 0)
    assert len(web.asked) == 4
    assert not list(home.glob("Documents/Obsidian Vaults/My Vault/*"))


def test_a_bad_home(home: Path, web: Web, ollama: FakeOllama):
    config = home / ".config/smolreader"
    (config / "config.toml").write_text('vault = "~/Documents/Gone"\ntheme = "gone"\n')
    use_ollama(config, ollama.url)
    ollama.models = installed()
    web.broken.add("bubbles")
    assert doctor(home) == (
        [
            "✓ Config       ~/.config/smolreader/config.toml",
            "✗ Theme        No theme gone",
            "               Press c in smolreader",
            "✗ Vault        Not a folder: ~/Documents/Gone",
            "               Press c in smolreader",
            "✓ Hacker News  5 articles",
            "✓ Lobsters     5 articles",
            "✗ Bubbles      HTTP 503",
            f"               Check {web.url}/feed/bubbles in ~/.config/smolreader/sites.toml",
            "✓ Paul Writes  1 article",
            f"✗ Ollama       No model {MODEL} in Ollama",
            f"               ollama pull {MODEL}",
        ],
        1,
    )


def test_a_new_home(tmp_path: Path):
    assert doctor(tmp_path) == (
        [
            "- Config  No file",
            "✓ Theme   Catppuccin Mocha",
            "- Vault   None",
            "          Press c in smolreader",
            "- Sites   None",
            "          Press a in smolreader",
            "- Ollama  No model",
            "          Press c in smolreader",
        ],
        0,
    )
    assert not list(tmp_path.iterdir())
