# smolreader spec

A small terminal browser for the article sites you like. You read an article, highlight it, write a note, and keep it as a Markdown file.

Status: draft for Paul, 2026-12-24. Put this file in the new repo as `spec/handoff.md`. Later changes go in `spec/decisions.md`, as in smolscribe.

Labels: **[Paul]** means Paul decided it. **[Default]** means the author chose it and Paul can overrule it. **[Tested]** means a throwaway script checked it on 2026-12-24.

## 1. Goal

You open one app and see new articles from all your sites. Each article appears once. You read it as clean text. What you keep is a file in your vault.

### In v1

- Sites that you define: Hacker News, Lobsters, Bubbles, any RSS or Atom feed, and web pages with no feed. [Paul]
- One merged list with duplicate links removed. [Paul]
- Clean article text from `pydefuddle`. [Paul]
- Highlights with the mouse and with keys. [Paul]
- One general note for the article, and inline notes on parts of the text. [Paul]
- Summaries and tag suggestions from a local Ollama model, when you press a key. [Paul]
- The smol look: Smol reads a book, and the themes match smolscribe. [Paul]

### Not in v1

- Comments inside the app. `d` opens the discussion in your browser.
- Unread counts, folders for sites, and sync between computers.
- Questions to the model about an article, and article picks by the model.
- A background process, notifications, and sites that need a login.
- Import and export of OPML files.
- A plugin system. A new kind of site is a pull request.

## 2. Constraints

These rules are more important than any feature.

1. **Files first.** Stored data is Markdown, TOML, JSON Lines or JSON. There is no database.
2. **Your vault is yours.** smolreader never overwrites, edits or deletes a file in the vault. It creates a new file, or it adds text to the end of a file that it created.
3. **The model is optional.** Every feature except `t` works with Ollama off.
4. **The model gets no tools.** Article text is untrusted. The app shows model output as text and never acts on it.
5. **No telemetry.** The app contacts only your sites, the pages that you open, and your Ollama address.
6. **Be polite to small sites.**
	- Fetch an article only when you open or save it. Never fetch articles in advance.
	- Refresh when the app starts and when you press `r`. Contact each site at most once in 10 minutes.
	- Send `ETag` and `Last-Modified` values back to the site.
	- Send a user agent with the app name and its URL.
	- Obey `Retry-After`.
7. **Remote text is only text.** Remove control characters and terminal escape codes from titles, articles and model output. Show Rich markup such as `[red]` as it is written.
8. **Safe requests.** Open only `http` and `https` links. Limits: 5 redirects, 20 seconds, 5 MB.
9. **One bad site never blocks the list.** Show the last good copy and mark the site.
10. **The key is only for comparison.** Always open the original URL, never the cleaned one.
11. **It works at 80x24.**

## 3. Data shapes

All types are frozen dataclasses in `model.py`. Parsers build them where data enters the app. Code inside the app trusts them.

```python
SiteKind = Literal["hackernews", "lobsters", "bubbles", "feed", "page"]
UrlKey = NewType("UrlKey", str)  # made only by url_key()


class Site:  # one entry in sites.toml
    id: str  # "hn", also the file name of its snapshot
    name: str  # "Hacker News"
    tag: str  # "HN", at most 3 characters, shown in the list
    kind: SiteKind
    url: str
    limit: int  # most items to read from the site
    links: str | None  # CSS selector, only for kind "page"


class Sighting:  # one site shows one link
    site_id: str
    key: UrlKey
    url: str  # the original URL
    title: str
    rank: int  # position on the site, from 1
    posted_at: datetime  # first_seen when the site gives no date
    first_seen: datetime
    discussion_url: str | None
    score: int | None
    comments: int | None
    feed_html: str | None  # article text, when the feed includes it


class Story:  # one row in the list
    key: UrlKey
    sightings: tuple[Sighting, ...]  # never empty


class Article:
    key: UrlKey
    url: str  # the address after redirects
    title: str
    author: str | None
    published: str | None
    markdown: str
    words: int


class NoArticle:
    reason: Literal["unreachable", "blocked", "not_html", "too_little_text"]


Extraction = Article | NoArticle  # a caller must handle both


class Highlight:
    id: str
    block: int  # paragraph number in the article
    start: int  # character positions in the plain text of the block
    end: int
    quote: str
    note: str | None  # the inline note on this highlight


class Assist:  # the model reply
    summary: str
    tags: tuple[str, ...]
```

## 4. Files

```text
~/.config/smolreader/
	config.toml               vault, folder, theme, mascot, model
	sites.toml                your sites, in sidebar order. You can edit it by hand
	themes/                   the same theme files as smolscribe
	templates/article.md.j2   optional, replaces the built-in note template
~/.local/share/smolreader/
	sites/<site id>.json      last good list from one site
	events.jsonl              opened, hidden, same_as, save_started, saved
	drafts/<hash>/            article.json, highlights.jsonl, note.md, assist.json
<vault>/Reading/
	2026-12-24 Why SQLite is enough.md
```

- Each site has its own file, so two refreshes never write the same file.
- `events.jsonl` only grows. The app adds one line and flushes it.
- All other files are written to a temporary path and then renamed.
- `<hash>` is the first 16 characters of the SHA-256 of the key.
- After 30 days, the app deletes an article draft that has no highlight and no note. It never deletes one that has either. [Default]

Example `sites.toml`:

```toml
[[site]]
id = "hn"
name = "Hacker News"
tag = "HN"
kind = "hackernews"
url = "https://news.ycombinator.com"
limit = 30

[[site]]
id = "bubbles"
name = "Bubbles"
tag = "B"
kind = "bubbles"
url = "https://bubbles.town/feed"      # or /feed/votes/5, /feed/cat/tech
limit = 30

[[site]]
id = "walks"
name = "Norfolk Walks"
tag = "NW"
kind = "page"
url = "https://walks.example"
limit = 20
links = "ul.posts a"
```

## 5. Key functions

Pure functions have no network, no files and no clock. The `now` value is an argument.

| Function | Pure | What it does |
| --- | --- | --- |
| `url_key(url) -> UrlKey` | yes | Makes the comparison key |
| `parse_hackernews`, `parse_lobsters`, `parse_bubbles`, `parse_feed`, `parse_page` | yes | Turn a site response into sightings |
| `find_links(html, base) -> list[LinkGroup]` | yes | Finds candidate article lists on a page, best first |
| `merge(sightings, events) -> list[Story]` | yes | Removes duplicates |
| `balanced(stories, now) -> list[Story]` | yes | Orders the All list |
| `to_blocks(markdown) -> list[Block]` | yes | Splits an article into paragraphs with sentence positions |
| `render_note(...) -> str` | yes | Makes the Markdown file |
| `discover(url) -> Discovery` | no | Finds what kind of site a URL is |
| `refresh(site) -> SiteResult` | no | Reads one site, returns new sightings or an error |
| `read(story) -> Extraction` | no | Gets the page and runs `pydefuddle` |
| `assist(article, known_tags) -> Assist` | no | Gets a summary and tags from Ollama |
| `save(key) -> Path` | no | Writes or extends the file in the vault |

### 5.1 Add a site

`a` in the app, or `smolreader add <url>`. `discover` tries these steps in order:

1. Is it a known site? Use its own parser.
2. Is the response RSS or Atom? Use `feed`.
3. Does the page name a feed in `<link rel="alternate">`? Use that feed.
4. If not, run `find_links` on the page.

The app shows the first 5 titles before it adds the site. For a page with no feed, `Tab` shows the next group of links, and `Enter` accepts one. The app stores the selector for that group.

[Tested] The first version of `find_links` groups links by their place in the page. It found the right list on 3 of 4 made-up layouts. It failed where article titles were short and a sidebar had long ones. This is why you must see and accept the group.

If a selector later finds no links, the site is marked `layout changed`. The app does not guess a new selector.

### 5.2 Remove duplicates

`url_key` does the following:

- Ignores `http` or `https`, `www.`, the default port, the fragment and the last `/`.
- Removes known tracking parameters: `utm_*`, `fbclid`, `gclid`, `mc_cid` and similar.
- Keeps every other parameter and sorts them. `ref` stays, because GitHub uses it for branches.
- Keeps the case of the path.
- Has rules for YouTube short links and for arXiv PDF and abstract pages.

[Tested] 6 pairs that must match do match, and 6 pairs that must differ do differ.

When you open an article and it redirects, or names a canonical URL on the same host, the app records a `same_as` event. The next merge uses it. The app never merges by title, because a wrong merge hides an article.

A post with no outside link, such as an Ask HN post, uses its discussion URL.

### 5.3 Order the All list

The list is a balanced mix. [Paul]

```text
score(story) = sum over its sightings of  1 / (10 + rank) * 0.5 ^ (age_hours / 48)
```

- Site scores are not compared. 200 points on Hacker News and 3 votes on Bubbles do not measure the same thing.
- A link on two sites gets points from both.
- When two scores are equal, the newest is first.

[Tested] The formula gives this order:

1. Number 10 on Hacker News and on Lobsters, 6 hours old
2. A new blog post, 3 hours old
3. Number 1 on Hacker News, 5 hours old
4. Number 30 on Hacker News, 8 hours old
5. A blog post that is 6 days old but still the newest on its blog

A single site keeps its own order. Articles older than 14 days leave the list. [Default]

### 5.4 Read an article

1. Use the stored draft if there is one. `R` gets the page again.
2. Get the page and run `pydefuddle`.
3. If the result has fewer than 50 words and the feed included the text, use the feed text.
4. If there is still no text, show the reason. `o` opens the browser.

The app never summarises a `NoArticle`. An article in a draft does not change under your highlights. If you press `R` on an article with highlights, the app finds each quote again. It marks the ones that it cannot find and keeps their text.

### 5.5 Highlight

- **Mouse.** Drag over any text, then press `h`.
- **Keys.** `j` and `k` move a cursor by sentence. `h` highlights the sentence. `v` starts a longer selection, and `w` and `b` change its end by one word.
- `h` on a highlight removes it. If it has an inline note, the app asks first.
- A selection over several paragraphs makes one highlight for each paragraph.

[Tested] Textual 8.2.8 reports a mouse selection as character positions in the plain text of the paragraph, also when the line wraps. These positions are not positions in the Markdown source when the paragraph has bold text or links. So the app stores the plain text positions and the quote.

### 5.6 Write notes

There are two kinds of note. [Paul]

**General note.** `n` opens a note box beside the article, so you can read while you write. Each article has one general note. Below 100 columns the box covers the lower half of the article.

**Inline note.** `i` adds a note to a part of the text.

- `i` uses the mouse selection if there is one. If not, it uses the highlight or the sentence under the cursor.
- An inline note always belongs to a highlight. If the text has no highlight, `i` makes one.
- If a selection covers several paragraphs, the note goes on the last highlight.
- The reader shows the note under its paragraph. `i` on that text opens the note again. If you delete all its text, the note goes and the highlight stays.

The app saves both kinds in the draft as you type.

In the saved file, an inline note is an Obsidian callout below its paragraph, as in smolscribe. [Default] A footnote was the other choice. An article can have its own footnotes, and the numbers can clash. A footnote also puts your words at the end of the file, away from the text.

### 5.7 Summary and tags

`t` starts one request to Ollama. The reply uses a JSON schema with `summary` and `tags`. [Paul: only when you press a key]

- The summary has at most 3 sentences.
- The model gets the tags that you already used and must prefer them. It suggests at most 4.
- `T` edits the tags. The app saves only the tags that you see.
- If the article does not fit the context, the app says `Too long for <model>`. It never cuts the text silently. This is the same rule as smolscribe D33.
- `Esc` cancels.

### 5.8 Save

`s` writes one file with everything: links, summary, note, highlights and the article. [Paul]

```markdown
---
title: Why SQLite is enough
url: https://sqlite.example.org/enough
author: Jo Bloggs
published: 2026-12-23
saved: 2026-12-24
tags: [sqlite, databases]
source: smolreader
---

[Hacker News](https://news.ycombinator.com/item?id=1) · [Lobsters](https://lobste.rs/s/abc)

## Summary

> Written by gemma4:e4b. Most small services never outgrow one SQLite file.

## Notes

Same limit as our session files.

## Highlights

- Writes from many machines are the real limit. [[#^b-2|Go to text]]
	- Note: Steal this for the queue design.

## Article

I have shipped the same boring database for nine years. ==Writes from many machines are the real limit.== ^b-2

> [!note] Writes from many machines are the real limit.
> Steal this for the queue design.
```

- A paragraph gets a `^b-` block ID only when it has a highlight.
- The app adds `==` marks only when the quote appears exactly once in the Markdown source of the paragraph. If not, the highlight is in the list only.
- The callout title is the highlighted text, cut to 60 characters. If a paragraph has two inline notes, it gets two callouts in text order.
- The callout goes after the full list, table, quote or code block when the highlight is inside one, so that it does not break the block.
- If the file name exists, the app uses `Why SQLite is enough 2.md`.
- If you add a note or highlight later, `s` adds a dated section to the end of the same file. A late inline note goes there with its quote, because the app never edits the middle of a saved file.
- If you moved or deleted the file, `s` creates a new one.
- The app writes `save_started` with the path before it creates the file. After a crash, it checks that path before it writes again. So two saves never make two files.
- `e` opens the saved file in `$VISUAL` or `$EDITOR`.

## 6. Screens

`smolreader-mock.png` shows the list and the reader at 80 columns. It is a throwaway mock.

| Screen | Contents |
| --- | --- |
| List | Site sidebar, articles, site tags, age, Smol |
| Reader | Title, summary, article with inline notes, tags, general note and highlights |
| Add site | URL, what was found, 5 titles |
| Settings | Vault, theme, model, mascot |
| Help | All keys |

- Opened articles are dim. `x` hides an article.
- The sidebar shows no unread counts. Articles that you ignore leave the list. [Paul]
- UI text follows the smolscribe rule: labels, values and key hints only.

**Smol.** The same character as in smolscribe, with a book. [Paul]

| When | Smol |
| --- | --- |
| List | Reads and turns a page |
| Refresh | Looks up from the book |
| Summary runs | Thinks |
| Saved | Cheers |
| Nothing new | Sleeps under the book |

Smol sits below the sites in the sidebar and hides when the sidebar is full. In the reader there is only a one-line face in the bar, so that Smol does not distract you. That follows smolscribe D40. The `[mascot]` settings are the same.

## 7. Code

```text
src/smolreader/
	model.py  urls.py  rank.py  blocks.py
	sites/      one parser per site kind, discover
	fetch.py    the only module that imports httpx
	extract.py  the only module that imports pydefuddle
	assist.py   the only module that talks to Ollama
	store/      snapshots, events, drafts
	writer.py   the only module that writes in the vault
	config/  api.py  cli.py  tui/
```

- Follow the smolscribe setup: Python 3.12 or later, uv, `uv_build`, Typer, Textual, ruff, ty, import-linter, pytest, Zensical.
- The CLI and the TUI use only `api.py`.
- Copy these parts from smolscribe: the theme files, Smol, the Ollama client and the file writer. Record the source commit. Do not import smolscribe, because it brings in the speech libraries. Make a shared package only when you must fix the same bug in both apps.
- Runtime dependencies: `textual`, `typer`, `tomlkit`, `jinja2`, `httpx`, `pydefuddle`, `feedparser`. Any other one needs a decision.

CLI commands:

| Command | Does |
| --- | --- |
| `smolreader` | Starts the app |
| `smolreader list [--site hn] [--json]` | Prints the merged list |
| `smolreader add <url>` | Adds a site |
| `smolreader save <url> [--summary]` | Saves any article |
| `smolreader doctor` | Checks the vault, sites and Ollama |

## 8. Build plan

Each step is one PR with its own proof.

| Step | Change | Needs | Proof |
| --- | --- | --- | --- |
| R0 | Repo, checks, spec | none | `make check` passes |
| R1 | Live site spike | R0 | Paul's Mac: a saved real response from each site, and the answers in section 9 |
| R2 | Types, `url_key`, parsers, merge, order, `list` | R1 | Parser tests use the saved responses. `smolreader list` runs on Paul's Mac |
| R3 | `extract`, `save` without a model | R0 | Save 10 real articles. Kill the app during a save, run it again, and find one file |
| R4 | List and reader screens, Smol | R2, R3 | Screenshots at 80x24, 100x30 and 160x45. Paul approves them |
| R5 | Highlights and notes | R4 | Mouse and key tests on text with bold, links and wrapped lines. An inline note in a paragraph, a list and a table. The file opens correctly in Obsidian |
| R6 | Add sites, page reader | R2, R4 | Paul adds 5 of his favourite sites, 2 without a feed |
| R7 | Summary and tags | R5 | Paul reads 10 summaries beside their articles and finds no invented facts |
| R8 | Settings, doctor, docs, installer, release | R7 | A clean install on Paul's Mac |

R3 needs a `pydefuddle` release that passes the original Defuddle test pages.

Targets for Paul's Mac. Nobody has measured these yet:

- The list appears from stored files in under 0.5 seconds.
- A refresh of 20 sites ends in under 10 seconds, and you can read during it.
- Key presses in a 10,000 word article show no visible delay.

## 9. Not proven yet

R1 must answer these. The three sites were blocked in the workspace where this spec was written.

1. Does `https://lobste.rs/hottest.json` still work, and does Lobsters allow an app like this? Its `robots.txt` blocked one automated reader.
2. The Hacker News API needs one request per story, so 30 stories need 31 requests. Is that fast enough?
3. Is the `favorites` number in the Bubbles feed the vote count? If it is not, show no score.
4. How many links do the three sites share on a normal day? If there are almost none, the balanced order still works, but duplicates matter less.

These risks remain after R1:

- `find_links` on real pages. Only made-up layouts were tested.
- Key selection by word. Only mouse selection was tested.
- Quality of summaries and tags from a small model.
