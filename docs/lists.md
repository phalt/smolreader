# Find an article

The sidebar shows your lists and your sites. Press `Left` to go to the sidebar and `Right` to go to the articles.

![The list of articles](screens/list-100x30.svg)

## The lists

| List | What it shows |
| --- | --- |
| **All** | The articles of the last 14 days from all your sites. Each article has one row, with the tag of each site that links to it. |
| **Later** | The articles that you put there with `l`. They stay until you take them out. |
| **Notes** | The articles that have a highlight or a note that is not in your vault. |
| **Saved** | The articles that you saved, with the date of the save. |
| A site | The articles that are in the feed now, in the order of the site. After them come the articles of the last 14 days that left the feed. |

**All** puts new articles and articles that are high on their site first. An article that is on two sites goes higher.

An article is dim after you read it.

## Keys

| Key | What it does |
| --- | --- |
| `j` `k` or `↑` `↓` | Move. |
| `Space` `PgUp` | Move one page. |
| `g` `G` | Go to the start or the end. |
| `Left` `Right` or `Tab` | Go to the sidebar or the articles. |
| `Enter` | [Read the article](reading.md). |
| `s` | [Save the article](saving.md) in your vault. |
| `l` | Put the article in **Later**, or take it out. |
| `x` | Hide the article. No key shows it again. |
| `d` | Open the discussion in your browser, for example on Hacker News. |
| `o` | Open the page in your browser. |
| `e` | Open the saved file in `$VISUAL` or `$EDITOR`. |
| `/` | Find a title. |
| `r` | Refresh. |
| `a` | [Add a site](sites.md). |
| `c` | Open the [settings](settings.md). |
| `?` | Show all the keys. |
| `q` | Quit. |

If you quit while smolreader saves an article, it completes the save first. It waits for at most 30 seconds.

## Find a title

Press `/` and type a part of the title. The list shows only the titles that have that text. Press `Enter` to go to the articles, or `Esc` to see all of them again.

![The find line](screens/find-100x30.svg)

The search looks at the titles in the list that you see. It does not look in the text of the articles.

## Print the list

```sh
smolreader list
```

This command prints the **All** list. The [command reference](cli.md#smolreader-list) shows how to print one site, or JSON.
