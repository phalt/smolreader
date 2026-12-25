# smolreader

A small terminal reader for the sites you follow. You read an article as clean text, highlight it, write notes, and keep it as a Markdown file in your vault.

You can save one article at a time. [spec/plan.md](spec/plan.md) shows what is built and what comes next.

## Save an article

1. Put the path of your vault in `~/.config/smolreader/config.toml`:

	```toml
	vault = "~/Documents/My Vault"
	folder = "Reading"   # optional, a folder in the vault
	```

2. Run `smolreader save <url>`. It prints the path of the new file.

Save the same article again to add your new highlights and notes. If you did not edit the file, smolreader writes it again. If you edited it, smolreader adds a dated section to the end and changes nothing else.

To change the format of the file, copy [article.md.j2](src/smolreader/render/templates/article.md.j2) to `~/.config/smolreader/templates/` and edit the copy.

## Development

You need [uv](https://docs.astral.sh/uv/).

```sh
make install   # install the dependencies and turn on the pre-push hook
make check     # run every check
uv run smolreader --version
```
