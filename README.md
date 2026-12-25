# smolreader

A small terminal reader for the sites you follow. You read an article as clean text, highlight it, write notes, and keep it as a Markdown file in your vault.

smolreader does nothing useful yet. [spec/plan.md](spec/plan.md) shows what is built and what comes next.

## Development

You need [uv](https://docs.astral.sh/uv/).

```sh
make install   # install the dependencies and turn on the pre-push hook
make check     # run every check
uv run smolreader --version
```
