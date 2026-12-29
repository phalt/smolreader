# Files

smolreader keeps plain text files. You can read all of them without smolreader.

| Path | What it holds |
| --- | --- |
| `~/.config/smolreader/config.toml` | Your [settings](config-reference.md). |
| `~/.config/smolreader/sites.toml` | Your [sites](sites.md#edit-your-sites). |
| `~/.config/smolreader/themes/` | Your [themes](themes.md#add-your-own-theme). |
| `~/.config/smolreader/templates/article.md.j2` | Your [template](templates.md). |
| `~/.local/share/smolreader/sites/` | The last good list of each site. |
| `~/.local/share/smolreader/events.jsonl` | The articles that you opened, hid or put in **Later**. |
| `~/.local/share/smolreader/saves.jsonl` | The files that smolreader wrote in your vault. |
| `~/.local/share/smolreader/drafts/` | One folder for each article that you opened. |

A folder in `drafts/` can have these files:

| File | What it holds |
| --- | --- |
| `article.json` | The text of the article, its address and its discussions. |
| `highlights.jsonl` | Your highlights and inline notes. |
| `note.md` | Your note on the article. |
| `assist.json` | The summary and the tags. |

Do not delete `saves.jsonl`. Without it, smolreader does not know which files in your vault it wrote, and the next save of an article makes a new file.

## Old articles

When smolreader starts, it deletes the copy of an article that you did not open or change for 30 days. It keeps the copy if one of these is true:

- The article has a highlight, a note, a summary or a tag.
- You saved the article.
- The article is in **Later**.

smolreader never deletes a file in your vault.
