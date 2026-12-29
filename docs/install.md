# Install

You need a Mac or a Linux computer, and [uv](https://docs.astral.sh/uv/getting-started/installation/). Then run:

```sh
uv tool install git+https://github.com/phalt/smolreader
```

uv puts the `smolreader` command in `~/.local/bin`. If your shell does not find the command, run `uv tool update-shell` and open a new terminal.

smolreader uses Python 3.14. uv downloads it if you do not have it.

Two more things are optional:

- An [Obsidian](https://obsidian.md) vault, or any other folder, to save articles in.
- [Ollama](https://ollama.com), to get [summaries and tags](summary.md).

Now follow the [quick start](quickstart.md).

## Update

```sh
uv tool upgrade smolreader
```

Your settings, sites and notes do not change. smolreader does not look for new versions by itself.

## Remove smolreader

```sh
uv tool uninstall smolreader
```

This command does not delete your files. To delete them, remove these folders:

- `~/.config/smolreader/`, your settings and your sites
- `~/.local/share/smolreader/`, the articles that you opened, with your highlights and notes

The articles that you saved stay in your vault.
