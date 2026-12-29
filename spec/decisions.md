# Decisions and grounding

This file amends [handoff.md](handoff.md). Where the two differ, this file wins. Each entry names the handoff section it changes.

Status key: **Decided by Paul**, **Default** (made here, Paul can overrule), **Open** (needs Paul).

## Grounding results (checked 2026-12-25)

The first eight rows come from [`spikes/live_sites.py`](../spikes/live_sites.py) or a single request with `curl`. They answer section 9 of the handoff. One run on one day, from a cloud machine, not from Paul's Mac.

| Question | Result |
| --- | --- |
| Does `lobste.rs/hottest.json` work? | Yes, HTTP 200. But `robots.txt` has `Disallow: /` for every agent that it does not name. The site also offers public RSS feeds for readers, and `lobste.rs/rss` has the same 25 stories. |
| Are 31 Hacker News requests fast enough? | Yes, 0.4 s with 10 at once. They are not needed. `news.ycombinator.com/rss` gives the 30 front page stories in one request, with the link, the date and the comments link. It has no points. |
| Is `favorites` in the Bubbles feed the vote count? | Yes. All 30 entries matched the votes on the front page. |
| How many links do the sites share? | Hacker News and Lobsters shared 5. Bubbles shared none. |
| Do the sites support `ETag`? | Only Lobsters sent `ETag` and `Last-Modified`. |
| Do the feeds include the article text? | Bubbles did for 20 of 30 entries (over 200 words). The other two never did. |
| How many linked articles can we read? | 74 of 85 (87%). Hacker News 25 of 30, Lobsters 21 of 25, Bubbles 28 of 30. The failures were paywalls (Reuters, NYT), X, YouTube, a status page, a dead host, a bot check that answers HTTP 200, and very short posts. |
| How long does `pydefuddle` take? | 0.02 s to 0.9 s for four smaller pages. 3.5 s for a page of 1.1 MB. |
| Is the new `pydefuddle` on PyPI? | No. PyPI has 0.1.0, which is the old converter. `main` has the 0.2.0 code that passes all 250 Defuddle test pages. |
| Is the name `smolreader` free on PyPI? | Yes, `pypi.org/pypi/smolreader/json` returns 404. |

## D1. The three sites are feeds (Default, 2026-12-25)

Amends §3, §4, §5, §5.1.

Hacker News, Lobsters and Bubbles all publish a feed with what the list needs. So there is one parser, `parse_feed`. `parse_hackernews`, `parse_lobsters` and `parse_bubbles` are not built. With D11, `Site` also loses `kind` and `links`, and `SiteKind` goes. `discover` maps the three home pages to their feed addresses.

- The discussion link comes from the `comments` element. Bubbles has none. Its entry text starts with an "Open on Bubbles" link, so `parse_feed` takes the link from there and removes that paragraph.
- `Sighting` loses `score` and `comments`. The order never used them, and no screen in §6 shows them.
- The cost is that the list cannot show Hacker News points or comment counts. If Paul wants them, Hacker News needs its own parser again.

## D2. `pydefuddle` comes from git until 0.2.0 is on PyPI (Default, 2026-12-25)

Amends §7, §8. `[tool.uv.sources]` pins a commit of `phalt/pydefuddle`. R3 adds it. R3 no longer waits for a release.

## D3. `pydefuddle` runs in its own process, without network requests (Default, 2026-12-25)

Amends §5.4.

- It is pure Python and took 3.5 s on a large page. In a thread it competes with the TUI for the interpreter lock, so keys can lag. `Esc` can also stop a process, but not a thread. R3 builds this and R4 measures the key delay.
- smolreader calls `defuddle`, never `defuddle_async`. The async call sends X links to `api.fxtwitter.com`, which breaks constraint 5. So X posts and YouTube transcripts open in the browser.

## D4. No publishing work while the repository is private (Default, 2026-12-25)

Amends §7, §8 (R8). Paul keeps the repository private and does not expect to share it soon. D28 changes this: there is a docs site now.

- v1 has no Zensical site, installer, PyPI release, change log or licence file. The README is the documentation. A GitHub Pages site would be public, also from a private repository.
- Paul installs with `uv tool install git+ssh://git@github.com/phalt/smolreader`.
- The `Private :: Do Not Upload` classifier makes PyPI refuse an upload.
- The user agent has the app name only. Its URL would be a 404 page.

## D5. One `make check` until the slow tests arrive (Default, 2026-12-25)

CI and the pre-push hook both run `make check`, which takes seconds. smolscribe splits it into fast and slow parts (smolscribe D51). R4 adds the first app tests and makes that split if the run gets slow.

## D6. Images show as text (Default, 2026-12-25)

The handoff does not mention images. The reader shows `[image: alt text]`. The saved file keeps the image link, so Obsidian loads the image from the site.

## D7. Notes that are not saved stay reachable (Default, 2026-12-25)

Amends §5.3, §6. The handoff has a gap. An article leaves the list after 14 days. Its draft stays on disk when it has a highlight or a note, but no screen shows it. The sidebar gets a **Notes** row that lists every article with a highlight or a note that is not in the vault.

## D8. Stories stay 14 days, and Later never expires (Decided by Paul, 2026-12-25)

Amends §4, §5.3, §6. A story can leave the Hacker News front page in hours.

- `sites/<site id>.json` holds every story fetched from the site in the last 14 days, not only the last list. A refresh updates the rank of a story that is still on the site. A story that left keeps its last rank and sinks with age.
- `l` puts a story in **Later**, or takes it out. `events.jsonl` records both. Later is a row in the sidebar. A story in Later never expires, so its sighting stays in the site file after 14 days.

## D9. A second save rewrites a file that you did not edit (Decided by Paul, 2026-12-25)

Amends §2 (constraint 2), §5.8. This differs from smolscribe D5.

- Constraint 2 is now: smolreader never changes or deletes text in the vault that it did not write. It replaces a file only when the file is byte for byte what smolreader last wrote.
- `save_started` and `saved` in `events.jsonl` record the path and the SHA-256 of the bytes. Before a second save, `writer.py` compares the file with that hash.
- Same hash: it writes the new note to a temporary file in the same folder, then renames it over the old one. The new highlight and its callout go in their place in the article.
- Different hash: you edited the file. The new notes go in a dated section at the end, as §5.8 says. smolreader never rewrites that file again.
- After a crash, a file that matches the hash in `save_started` is a finished save.

## D10. A save always includes the full article (Decided by Paul, 2026-12-25)

Confirms §5.8. Pages disappear, so the file keeps the text. There is one save key and no setting for this.

## D11. v1 reads feeds only (Decided by Paul, 2026-12-25)

Amends §1, §3, §5, §5.1, §8. Paul first kept pages with no feed in v1, then could not name a blog that has none.

- `parse_page`, `find_links`, the CSS selector in `sites.toml` and the `layout changed` mark are not built.
- `discover` accepts a feed address, or a page that names a feed. For any other page, the app says `No feed found`.
- `smolreader save <url>` still saves any single article.

## D12. Python 3.14 (Decided by Paul, 2026-12-25)

Amends §7. `.python-version` and `requires-python` both say 3.14, so CI, the cloud sessions and Paul's Mac run the same version. uv downloads it when the computer does not have it.

## D13. The first sites (Decided by Paul, 2026-12-25)

Amends §4, §5.3. Paul follows Hacker News, Lobsters, Bubbles and his blog, `paulwrites.software`. Paul dropped Techmeme: its feed links to its own pages, and most of its articles are behind paywalls. v1 needs no OPML import for four sites.

The blog names its feed (`/feed.xml`) in the page. The feed has 20 posts with dates, `ETag` and `Last-Modified`, and a short summary of each post. `pydefuddle` read the five newest posts.

## D14. The 14-day limit is for the All list only (Default, 2026-12-25)

Amends D8, §5.3. The newest post on Paul's blog was 40 days old, so with a limit everywhere the blog would always look empty.

- **All** shows stories from the last 14 days.
- The row of one site shows every story that is in its feed now, and the stories from the last 14 days that left the feed.
- The site file keeps the same stories, and the stories in Later.

## D15. The mock is the target for the screens (Default, 2026-12-25)

Amends §6. [`smolreader-mock.png`](smolreader-mock.png) is the mock that the handoff names. R4 and R5 follow its layout and colours. It confirms that the list shows no points or comment counts (D1). It has two things that the handoff text does not describe:

- A **Saved** row. It lists the articles that you saved to the vault. `Enter` opens the draft, and `e` opens the file. The sidebar starts with All, Later (D8), Notes (D7) and Saved, then the sites.
- `/: find`. It filters the titles in the list that you see. It does not search the article text.

The sites in the mock are examples. D13 has the real ones.

## D19. The sentence cursor appears on demand (Decided by Paul, 2026-12-25)

Amends §5.5. Paul chose this after the spike in [PR 3](https://github.com/phalt/smolreader/pull/3). The page stays clean while you read.

- `j` and `k` scroll three lines.
- `v` shows the cursor on the first sentence in view. Then `j` and `k` move it by sentence, and `h` highlights that sentence.
- A second `v` starts a selection. `w` and `b` change its end by one word, and `h` highlights it.
- `Esc` hides the cursor. When no cursor shows, `Esc` goes back to the list.
- `i` with no cursor and no mouse selection shows the cursor. It does not guess a sentence. (Default)
- The mouse works as in §5.5.

D17 and D18 belong to R3.

## D16. One writer for each file (Default, 2026-12-25)

Amends §4, §5.8, D8, D9. The parts are built in parallel, so no two parts share a stored file or its format.

- `events.jsonl` holds what you do in the list: opened, hidden, Later, and `same_as`.
- `saves.jsonl` holds `save_started` and `saved`. Only the code that saves writes it.
- `store/files.py` has the only functions that write in the data folder. A replaced file has the old bytes or the new bytes. A log line that a crash cuts is skipped.
- `text.py` removes escape codes and control characters (constraint 7). Each parser calls it where remote text enters the app.
- `NoArticle` has two more reasons, `too_big` and `unreadable`. `Assist` has the name of the model.

## D17. How an article is read (Default, 2026-12-25)

Amends §5.2, §5.4, §7, D3.

- `markdown-it-py` splits an article into blocks. It is a new runtime dependency, but no new package, because `pydefuddle` and Textual install it. The reader and the saved file then agree on the block numbers.
- `pydefuddle` starts again for each article, in a new process. The start takes about 0.7 s of the times below. `Esc` can stop it, but not the page request, which can take 20 s.
- Two addresses are one draft only when the page names the other address and both texts have the same title and the same first 300 characters. Some sites give one canonical link to many pages. The first article that names an address is joined to it before anyone sees the other page, as §5.2 says.
- A page that redirects to the home page of its site records no `same_as`.
- When the page has no article, the longest feed text of the story is used.

| Page | Size | Words | From the page response to the article |
| --- | --- | --- | --- |
| A post on Paul's blog | 14 KB | 387 | 0.7 s |
| sqlite.org, When to use | 21 KB | 2,363 | 0.8 s |
| jvns.ca, a post | 35 KB | 2,830 | 0.8 s |
| danluu.com, Web bloat | 58 KB | 4,327 | 0.8 s |
| Wikipedia, SQLite | 368 KB | 3,483 | 1.5 s |

Median of three runs in a cloud session, with one page at a time.

## D18. What a save writes (Default, 2026-12-25)

Amends §5.8, D9.

- The file name is `<date> <title>.md`. §4 shows the date and §5.8 does not.
- A record in `saves.jsonl` also holds the notes and highlights that are in the file, so a later save knows which ones are new.
- When the file is not where the last save put it, the next save makes a new file.
- A rewrite keeps the first `saved` date, so a save with no change writes nothing.
- When smolreader cannot know if a note is already in a file that you edited, it adds the note again. It never leaves one out.
- After you edit the file, a new summary or new tags do not go in it. D24 changes that.

## D20. How the screens work (Default, 2026-12-25)

Amends §5.6, §6, D5, D7, D15.

- `Left` goes to the sites and `Right` goes to the articles. `Tab` does both.
- The footer shows `l: later` where the mock shows `a: add site`. R6 adds `a`, and the footer must still fit in 80 columns.
- `d` opens the discussion on the site that you look at. In the other lists it opens the first site in the sidebar that has one. A story on two sites has two discussions, and only the first one opens.
- An article is dim when you read it, or when `o` opens its page. An article that the app cannot read does not get dim.
- A line of an article has at most 80 cells, also on a wide screen.
- A table that is too wide wraps its cells. A table that has too many columns shows one cell on each line.
- The positions of a highlight count in `Prose.text`: the text of a block with no Markdown marks, no bullets and no line wraps. A mouse selection in `ArticleView` gives the same positions. R5 must use them.
- Quit does not wait for a slow site. When a save did not end, the terminal shows `Saving: <title>` and the app waits for it, for 30 seconds at most. `Ctrl+C` stops the wait.
- A file that you moved or deleted in the vault does not bring its article back to Notes. Only a new highlight or a new note does.
- While the app loads a list, no key acts on the articles of the list before it.
- A new list does not move the cursor from its article. After the start, the cursor stays at the top until you move it, so that you see the new articles.
- The tests run in parallel with `pytest-xdist`, a new development dependency, so `make check` stays one command (D5).

| Key delay in a cloud session | Keys | Median | Worst |
| --- | --- | --- | --- |
| `j` in an article of 10,032 words | 30 | 8 ms | 49 ms |
| `j` in the list, while the app reads a page of 1.2 MB | 99 | 9 ms | 46 ms |

`uv run python -m tests.e2e.key_delay` measures them again. Nobody has measured them on Paul's Mac.

## D21. How you add a site (Default, 2026-12-26)

Amends §5.1, §6, D1, D16, D20.

- `a` in the app and `smolreader add <url>` accept a home page or a feed address. An address with no `https://` gets one.
- The home pages of all four of Paul's sites name their feeds (checked 2026-12-26). So the app has no table of home pages, and `discover` needs only the page.
- A page can name more than one feed. The Bubbles home page names more than 10. The app gets the first one that works. `Tab` gets the next one, and the app asks for each feed only when you look at it. It shows at most 10 feeds of one page. A feed that does not work leaves the count.
- When you already have the main feed of a page, the app says `Already added`. To add another feed of that page, give its address.
- The app proposes the name and the tag from the title of the feed. You can change both before you add the site. The ID comes from the name.
- A feed with no articles is a good feed. You can add it.
- The new site goes at the end of `sites.toml`. The app adds text and changes no other byte, so your comments and your order stay. When the file has an error, the app shows the error and does not write.
- The articles that you see before you add the site are its first list. The app does not ask the site again for 10 minutes.
- A page that has a feed but does not name it gives `No feed found`, as D11 says. danluu.com is an example. Give the feed address there.
- At 80 columns the footer of the articles has room for `a: add`, not for `a: add site`. The footer of the sidebar has the full text.

## D22. How highlights and notes work (Default, 2026-12-26)

Amends §5.5, §5.6, D19.

- `Esc` ends one thing at a time: the mouse selection, the selection with keys, the cursor, the note box, and then the article.
- `h` with no cursor and no selection shows the cursor, as `i` does (D19).
- The cursor stops at each sentence. The app knows `Dr.`, `U.S.`, `Fig. 3` and footnote numbers. A sentence that starts with a small letter, such as `npm is slow.`, stays with the one before it. The cursor also stops at each row of a table, and once in a code block. It does not stop at the summary, the tags or your notes.
- When you scroll away from the cursor, it moves to the first sentence in view. A key never acts on text that you cannot see: a mouse selection that leaves the view ends.
- Three things scroll the text except `j` and `k`, and only when the text would not be in view: `w` and `b` show the end of the selection, the note box shows the text of an inline note, and a smaller view shows the cursor.
- A mouse selection that goes out of the article ends at the row of the mouse. A double click selects nothing.
- Two highlights never overlap. A selection that touches a highlight becomes one highlight with it, and keeps the note. A selection inside a highlight is the highlight, so `h` removes it.
- With the note box open, `Tab` goes to the article and back. You can scroll and highlight while the box stays open.
- The box shows the start of the text that an inline note is on.
- A line that you broke by hand in `highlights.jsonl` does not show. The app keeps it in the file, at the end.
- A note goes to the disk 0.3 seconds after you type, and when you leave the box, save or quit.
- The first highlight opens the panel at the side, so the lines of the article get shorter at 80 columns. The line at the top stays at the top.

| Key delay in a cloud session, 10,032 words | Keys | Median | Worst |
| --- | --- | --- | --- |
| `j` with the cursor | 20 | 10 ms | 12 ms |
| `j` with the cursor and 49 highlights | 20 | 10 ms | 18 ms |
| `h`, highlight 1 | 1 | 29 ms | 29 ms |
| `h`, highlight 50 | 1 | 25 ms | 25 ms |
| A letter in the note | 5 | 5 ms | 10 ms |

## D23. smolreader removes menus that `pydefuddle` keeps (Default, 2026-12-26)

Amends §5.4, D3.

- Defuddle keeps some menus, such as the `<div class="nav">` in a table cell on the oss-security pages. `pydefuddle` must match Defuddle, so `extract.py` removes these menus.
- `extract.py` removes a block that has the name of a menu as its class or id, such as `nav`, `navbar` or `main-menu`. The block must also have three or more links, and links must be 60% or more of its text.
- A feed entry keeps all its text.
- The rule removed a block in two of the 250 test pages of Defuddle, and the output of all 250 stayed the same.
- A menu with another name can still get through.

## D24. How the summary and the tags work (Default, 2026-12-26)

Amends §5.7, §5.8, D16, D18.

- `t` and `T` work in an article, not in the list. The summary shows at the top of the article, and the footer of the list has no room.
- `config.toml` gets an `[ollama]` table with `model`, `url` and `num_ctx`. The defaults are the ones of smolscribe. With no `model`, `t` says `No model in` and the path of `config.toml`.
- `Esc` ends one thing at a time, as in D22. The request comes after the note box and before the article. So `Esc` in a note does not stop a summary. When you leave the article, the request also stops.
- You can read, highlight and save while the request runs. When you are at the start of the article, the summary shows there. In other places the text does not move, and the app says `Summary ready`. A cursor always stays in view. When there is no room for the summary above it, the app also says `Summary ready`.
- A second `t` replaces the summary. It keeps the tags when there are any, because you can have edited them. To get new suggestions, remove all tags with `T` and press `t`.
- `T` works with Ollama off, and before the first `t`. It opens one line in the place of the footer.
- The footer of the article shows `t: summary` in the place of `d: discuss`, because 80 columns have no room for both. `d` still works, and `?` shows it.
- "The tags that you already used" are the tags in your saved articles, the most used first. A suggestion that you did not save does not count. A tag that you type keeps its capitals, but a tag that you already used gets that spelling.
- After you edit the saved file, the next save puts a new summary and new tags in the dated section. The tags are in the text there, as `#sqlite`, because smolreader never changes the start of a file that you edited. Obsidian finds them the same way. A tag that you remove later stays in that file.
- `smolreader save <url> --summary` gets a summary before it saves. When Ollama fails, it saves the article without one, says why, and exits with code 1.
- The request says after the article, too, which language to use. With the rule only at the start, `gemma4:e4b` wrote about one long English article in French or Spanish, 5 times of 5.
- The model must not guess if the author is a man or a woman. Without that rule, it wrote "he" about an author whose article does not say so. With the rule, it still did that in 1 of 6 tries.
- Tried with Ollama 0.40.26 and `gemma4:e4b` on a cloud computer with 4 cores and no GPU: 35 s for an article of 370 words. Nobody has measured it on Paul's Mac.

## D25. Getting an article again, and old drafts (Default, 2026-12-26)

Amends §4, §5.4, D8, D16, D22.

`R` in an article gets its page again.

- `R` works in an article, not in the list. `?` shows it. The footer of the article has no room for it at 80 columns.
- The old text stays until the new text is ready. You can read, highlight and write notes while the app gets the page. `Esc` stops the request, in the same place as a summary (D24). Only one of `t` and `R` runs at a time.
- When the page gives no article, the app says why and keeps the old text. It does not use the feed text here, because that is often only a part of the article.
- The app keeps the old text and shows `R: replace` when the new text has less than half of the words, or another title. Some sites answer with a bot check, a paywall or their home page, and with HTTP 200. A second `R` replaces the text, and `Esc` keeps the old one. When you write or select at that moment, the app also says `New text`.
- The quote of a highlight says where it is. The stored position is only the place to look first. When the quote is not there, the app looks in the plain text of all blocks and takes the place nearest to the old block. Two highlights never get the same place. The highlight keeps its ID and its note. When a block that moved has the quote more than one time, the highlight goes to the first.
- The app does this each time that it opens or saves a draft. So `R` replaces one file, and a crash breaks nothing.
- A quote that is not in the text gets block 0, the number for text that is not in the article. The panel lists it under `Not found`, with its note. The saved file lists it with no link. A later `R` looks for it again. No key removes it.
- The summary and the tags stay. `t` makes a new summary.
- The vault changes only when you press `s`. D9 applies: a file that you edited keeps its old article.
- On a page that the app could not read, `R` tries again.
- Tried with the oss-security article of 24 December: the menu went, and three highlights moved with their quotes.

The app removes old drafts when it starts.

- The app deletes a draft 30 days after you last opened or changed it.
- These keep a draft: a highlight, a note, a summary, a tag, a save to the vault, and Later. A summary and tags count because you asked for them, and because the app cannot tell a tag that you typed from a tag of the model. A saved article counts because the Saved list opens its draft.
- A line in `highlights.jsonl` that the app cannot read also keeps the draft, because it can have a note (D22). A file that is not from smolreader also keeps it, but `.DS_Store` and a temporary file that a crash left do not.
- 1,000 old drafts, 500 of them to delete: 0.34 s on the first start and 0.02 s on the next, in a cloud session.

## D26. How the settings, the doctor and the fast start work (Default, 2026-12-26)

Amends §4, §6, §7, D24.

- `c` opens the settings from the list. An article has no key for them.
- A theme and a new look of Smol show while you move in the list, before you choose. `Esc` brings back what you had.
- `Ctrl+S` saves and stays on the screen. `Esc` then goes back with no question.
- The app writes only the values that you changed, and only when the whole new file is correct. The rest of `config.toml` does not change, also what you edited while the settings were open. A vault in your home folder gets a `~`. There is no backup file.
- The list of models comes from Ollama. When your model is not there, the list still shows it. When Ollama does not reply, you see why and you can type a name.
- The address of Ollama and the size of the context are not on the screen. They are in `config.toml`.
- An empty line removes the vault and the model, and gives the default folder. A vault that is not a folder is refused.
- `smolreader doctor` asks the sites as `r` does, so the 10-minute rule holds. It asks the system if it can write in the vault, but it never writes there. `-` is something that you did not set up. Only `✗` gives exit code 1.
- `httpx`, `jinja2`, `feedparser`, `markdown-it-py` and `tomlkit` load when the app first needs them. With no arguments, `smolreader` starts without Typer, because Typer loads `pydantic`, and the two take 0.14 s. `sites.toml` is read with `tomllib`, which is a part of Python.

| From the start of the process to the list | Runs | Before | After |
| --- | --- | --- | --- |
| 4 sites, 120 articles | 11 | 0.64 s (0.62 to 0.68) | 0.43 s (0.42 to 0.45) |
| 20 sites, 520 articles | 9 | 0.71 s (0.67 to 0.75) | 0.49 s (0.48 to 0.52) |

Median and range in a cloud session with 4 cores, with all sites due for a refresh. The runs before and after alternate. An empty Textual app takes 0.25 s of this. The first article after a start opens 0.03 s later than before. During the first refresh, the slowest key takes 50 ms. Nobody has measured the start on Paul's Mac.

## D27. How the app shows that an article loads (Default, 2026-12-29)

Amends §5.4, §6, D3, D17.

A thread sends the page to the process that reads it, in one `communicate()` call with no timeout.

- Python 3.14.0 has an error: after a timeout, `communicate()` does not send the rest of the input. The app looks for `Esc` every 0.05 s with such a timeout. So a page that was larger than the pipe did not arrive, and the app said `Cannot read the page` after 60 s. Python 3.14.1 to 3.14.6 do not have the error.
- The app looks for `Esc` while the thread waits. Tried with a page of 300 KB on Python 3.14.0 and 3.14.6. A temporary file also works, but then a full temporary folder stops the app.

The screen shows each step while an article loads.

- There are two steps: `Getting the page` and `Reading the article`. A step that ended has a `✓`. The step that runs has a spinner and its time in seconds.
- Smol is above the steps. It looks up while the app gets the page, and it thinks while the app reads the article. When the window is too small, Smol hides.
- `animate = false` stops the spinner and Smol. The seconds still count.
- An article that has a draft shows no step, because the app does not get its page.
- When the page gives no article and the app uses the feed text (D17), the step is also `Reading the article`.
- When the app cannot read the page, the reason replaces the steps. `R` starts the steps again.
- `R` in an open article does not show the steps. The old text stays there (D25).

## D28. The docs site (Decided by Paul, 2026-12-29)

Amends D4. Paul makes the repository public and asked for docs like the ones of smolscribe.

- The docs are in `docs/`, and Zensical builds them. The pages have the reference text that was in the README.
- The site is at `https://phalt.github.io/smolreader/`, from the `gh-pages` branch, as for zoetty. There is no domain for smolreader. (Default)
- The screenshots come from `tests/tui/screens.py`, at 100x30. (Default)
- A change that you can see in the app also changes its page in `docs/`. (Default)
- The rest of D4 stays: no installer, no PyPI release and no change log.

## Open questions

None.
