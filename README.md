# smolreader

A small terminal reader for the sites you follow. You read an article as clean text, highlight it, write notes, and keep it as a Markdown file in your vault.

smolreader is not finished. You can read, highlight and save articles, and write notes. [spec/plan.md](spec/plan.md) shows what comes next.

## Follow sites

Press `a` in the app, or run this command:

```sh
uv run smolreader add paulwrites.software
```

Give the address of the site or of its RSS or Atom feed. smolreader shows the name, the tag and the first 5 titles before it adds the site. In the app, you can change the name and the tag first. If the page names more than one feed, `Tab` shows the next one. If smolreader says `No feed found`, look for the feed address on the site and give that.

smolreader adds the site to the end of `~/.config/smolreader/sites.toml`. You can also edit that file. There you change the order, or remove a site.

```toml
[[site]]
id = "hn"            # a-z, 0-9 and -
name = "Hacker News"
tag = "HN"           # at most 3 characters
url = "https://news.ycombinator.com/rss"

[[site]]
id = "lobsters"
name = "Lobsters"
tag = "L"
url = "https://lobste.rs/rss"

[[site]]
id = "bubbles"
name = "Bubbles"
tag = "B"
url = "https://bubbles.town/feed"

[[site]]
id = "paul-writes"
name = "Paul Writes"
tag = "PW"
url = "https://paulwrites.software/feed.xml"
limit = 10           # the most stories to read, 30 if you leave it out
```

Then start the app:

```sh
uv run smolreader
```

| Key | Does |
| --- | --- |
| `j` `k` `Enter` `Esc` | move or scroll, read, go back |
| `Left` `Right` | the sites, the articles |
| `v` | show a cursor. `j` `k` then move it by sentence. `v` again selects, and `w` `b` change the end by one word |
| `h` | highlight the sentence, the selection or the text that you selected with the mouse. On a highlight, remove it |
| `i` `n` | write a note on that text, write the note for the whole article |
| `s` | save the article in your vault |
| `l` | put the article in Later, or take it out |
| `a` | add a site |
| `x` | hide the article |
| `d` `o` | open the discussion or the page in your browser |
| `e` | open the saved file in `$VISUAL` or `$EDITOR` |
| `/` | find a title in the list |
| `r` | refresh |
| `?` `q` | show all keys, quit |

You can also print the stories:

```sh
uv run smolreader list              # all sites, one row for each article
uv run smolreader list --site hn    # one site, in its own order
uv run smolreader list --json
```

The list shows the last 14 days. One site also shows older posts that are still in its feed. smolreader asks each site at most once in 10 minutes.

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
