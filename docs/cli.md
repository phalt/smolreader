# Command reference

Add `--help` to a command to see its options in your terminal.

## `smolreader`

Opens the app. [Find an article](lists.md#keys) and [Read an article](reading.md) list the keys.

| Option | What it does |
| --- | --- |
| `--version` | Show the version. |
| `--install-completion` | Set up tab completion for your shell. |
| `--show-completion` | Print the tab completion script. |

## `smolreader list`

Refreshes your sites and prints the articles of the last 14 days, one row for each article:

```text
HN L B   11h  Writing a terminal emulator
HN L      6h  Why SQLite is enough for most things
B         9h  A year of film photography
```

| Option | What it does |
| --- | --- |
| `--site ID` | Print one site, in its own order. `ID` is the `id` in [`sites.toml`](sites.md#edit-your-sites). |
| `--json` | Print JSON. |

With `--json`, each article has these keys:

```json
{
  "title": "Why SQLite is enough for most things",
  "url": "https://sqlite.example/enough",
  "posted_at": "2026-12-25T08:05:00+00:00",
  "sites": [
    {
      "id": "hn",
      "rank": 2,
      "discussion_url": "https://hn.example/item/1"
    }
  ]
}
```

If a site does not reply, the command prints the reason to the error output and prints the last good list.

## `smolreader add URL`

Finds the feed of a site, shows its first 5 titles, and asks before it [adds the site](sites.md#add-a-site-with-a-command).

## `smolreader save URL`

[Saves an article](saving.md#save-with-a-command) in your vault and prints the path of the file.

| Option | What it does |
| --- | --- |
| `--summary` | Get a [summary and tags](summary.md) from Ollama first. |

## `smolreader doctor`

[Checks your settings, sites and Ollama](doctor.md). Exits with code 1 if there is a problem.
