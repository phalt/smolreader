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

Hacker News, Lobsters and Bubbles all publish a feed with what the list needs. So `SiteKind` is `Literal["feed", "page"]`, and `parse_hackernews`, `parse_lobsters` and `parse_bubbles` are not built. `discover` maps the three home pages to their feed addresses.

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

Amends §7, §8 (R8). Paul keeps the repository private and does not expect to share it soon.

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

## D11. Pages with no feed stay in v1 (Decided by Paul, 2026-12-25)

Confirms §1, §5.1. The recommendation was to move them after v1. The work is its own PR (R9), because `find_links` is the least proven part. R9 lands before R8, which finishes v1.

## D12. Python 3.14 (Decided by Paul, 2026-12-25)

Amends §7. `.python-version` and `requires-python` both say 3.14, so CI, the cloud sessions and Paul's Mac run the same version. uv downloads it when the computer does not have it.

## D13. Paul's sites, and the Techmeme feed (Decided by Paul for the sites, Default for the rest, 2026-12-25)

Amends D1, §3, §5.4. Paul follows Hacker News, Lobsters, Techmeme, Bubbles and his own blog. v1 needs no OPML import for five sites.

[`spikes/techmeme.py`](../spikes/techmeme.py) checked `www.techmeme.com/feed.xml`:

- It has 15 items, `ETag` and `Last-Modified`. Each item links to a page on Techmeme, not to the article. The article link is in the description. All 15 items had it.
- So `sites/feed.py` keeps a small table by host with the rules for feeds that hide a link. Techmeme: the headline link in the description is the article, and the item link is the discussion. Bubbles: the "Open on Bubbles" link is the discussion (D1). `SiteKind` does not change. Without this rule, Techmeme stories never match the same story on Hacker News.
- `pydefuddle` got text from 7 of the 15 articles. Seven gave HTTP 401 or 403 (NYT three times, Bloomberg, Politico, The Information, Reuters). X gave no text. For these the reader shows the text from the feed, with the reason and `o: open in browser`. The app does not try to pass a paywall.

## Open questions

| # | Question | Recommendation |
| --- | --- | --- |
| O6 | What is the address of Paul's blog? | Test its feed before R2. |
| O7 | Which sites with no feed does Paul want (D11)? The sites in D13 all have a feed, except the blog, which is not checked. | Name two or more before R9, so that the tests use them. |
