# smolreader

A small terminal reader for the sites you follow. You read an article as clean text, highlight it, write notes, and keep it as a Markdown file in your vault.

smolreader is not finished. You can read, highlight and save articles, write notes, get summaries from a model on your computer, and change the settings in the app. [spec/plan.md](spec/plan.md) shows what comes next.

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
| `t` `T` | get a summary and tags from Ollama, edit the tags |
| `R` | get the page of the article again |
| `s` | save the article in your vault |
| `l` | put the article in Later, or take it out |
| `a` | add a site |
| `c` | change the settings |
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

## Change the settings

Press `c` in the list. You can change the vault, the folder in the vault, the theme, the model, and Smol, the mascot. `Enter` changes a row. A theme and a new look of Smol show while you move in the list. `Ctrl+S` saves, and `Esc` goes back to the articles. If you have changes that you did not save, smolreader asks first.

The settings are in `~/.config/smolreader/config.toml`. You can also edit that file:

```toml
vault = "~/Documents/My Vault"
folder = "Reading"          # a folder in the vault
theme = "catppuccin-mocha"

[mascot]
body = "cat"
colour = "mauve"
size = "normal"
item = "crown"
animate = true
```

Each line is optional. The app writes only the values that you change, so your comments and the order stay. If the file has an error, the app shows it and does not write.

## Find a problem

```sh
uv run smolreader doctor
```

The command checks the settings, the vault, each site and Ollama. `✓` is good, `-` is something that you did not set up, and `✗` is a problem. The line below a problem tells you what to do. With a problem, the exit code is 1.

```text
✓ Config       ~/.config/smolreader/config.toml
✓ Theme        Catppuccin Mocha
✗ Vault        Not a folder: ~/Documents/My Vault
               Press c in smolreader
✓ Hacker News  30 articles
✓ Lobsters     25 articles
- Ollama       No model
               Press c in smolreader
```

smolreader asks each site at most once in 10 minutes, also here. If it asked a site a short time ago, you see the result of that time.

## Save an article

1. Set your vault. Press `c` in the app, then `Enter` on `Vault`.

2. Press `s` on an article, or run `smolreader save <url>`. The command prints the path of the new file.

Save the same article again to add your new highlights, notes, summary and tags. If you did not edit the file, smolreader writes it again. If you edited it, smolreader adds a dated section to the end and changes nothing else.

To change the format of the file, copy [article.md.j2](src/smolreader/render/templates/article.md.j2) to `~/.config/smolreader/templates/` and edit the copy.

## Get a summary and tags

1. Install [Ollama](https://ollama.com) and get a model, for example with `ollama pull gemma4:e4b`.

2. Press `c` in the app, then `Enter` on `Model`, and choose the model.

3. Press `t` in an article. The summary shows at the top, and the tags show at the end.

You can read, highlight and save while the model works. `Esc` stops it. When you press `t` again, you get a new summary and your tags stay. To get new tags, remove all tags with `T` first. `T` also works without Ollama.

The model gets the tags that are in your saved articles, and it must use them when they fit. When the article does not fit in the context, smolreader says `Too long for gemma4:e4b`. It never cuts the article. Use a larger `num_ctx`. That value and the address of Ollama are only in `config.toml`:

```toml
[ollama]
model = "gemma4:e4b"
url = "http://localhost:11434"
num_ctx = 32768                  # the size of the context in tokens
```

You can also save an article with a summary:

```sh
uv run smolreader save <url> --summary
```

When Ollama fails, smolreader saves the article without a summary and says why.

## Get an article again

Press `R` in an article to get its page again, for example after an update. Your notes, summary and tags stay. Each highlight goes with its quote, and the panel lists a quote that is not in the new text under `Not found`. When the new text is much shorter or has another title, smolreader asks first: press `R` again to replace the text, or `Esc` to keep the old one. The file in your vault changes only when you press `s`.

smolreader keeps a copy of each article that you open. When it starts, it deletes the copies that you did not open or change for 30 days. It never deletes a copy that has a highlight, a note, a summary or a tag. It also keeps the articles that you saved or put in Later.

## Development

You need [uv](https://docs.astral.sh/uv/).

```sh
make install   # install the dependencies and turn on the pre-push hook
make check     # run every check
uv run smolreader --version
```
