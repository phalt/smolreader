# v1 build plan

This plan turns [handoff.md](handoff.md) and [decisions.md](decisions.md) into PRs. Each PR is one change with its own proof. Check a box only with evidence: a test, a command and its output, or a recording. Work on R2 and later starts when Paul says go.

"Live" means a run on Paul's Mac.

## Order

| PR | Change | Needs | Paul reviews before merge |
| --- | --- | --- | --- |
| R0 | Repository, checks, spec | none | yes |
| R1 | Live site spike | none | no |
| R2 | Feeds, duplicates, order, `smolreader list` | R1, O6 | no |
| R3 | Read and save, no model | R0 | the saved files |
| R4 | List and reader screens, Smol | R2, R3 | yes, screens |
| R5 | Highlights and notes | R4 | yes, keys and screens |
| R6 | Add sites in the app | R4 | yes, screens |
| R7 | Summary and tags | R5 | yes, screens and summaries |
| R9 | Pages with no feed | R6, O7 | yes, screens |
| R8 | Settings and doctor | R7, R9 | yes, screens |

R2 and R3 are independent and can run at the same time. R2 owns `model.py`, `urls.py`, `rank.py`, `sites/`, `fetch.py` and the snapshots. R3 owns `extract.py`, `writer.py` and the drafts, and lands its types in `model.py` after R2.

Paul can use the app every day after R4: refresh, read, save. Use it for a week before R7, and let that week change the plan.

## R0. Repository

- [x] `main` exists and is the default branch. The repository is private.
- [x] `make check` passes: ruff, ty, import-linter, pytest. The import contract fails on a probe `import httpx`.
- [x] `uv run smolreader --version` prints `smolreader 0.0.0`.
- [x] CI is green on the PR (PR 1).

## R1. Live site spike

- [x] `uv run spikes/live_sites.py` answers the four questions in handoff §9. See the grounding table.
- [x] Techmeme: `uv run spikes/techmeme.py` (D13).
- [ ] Paul's blog (O6).

## R2. Feeds and the list

- [ ] Files: `model.py`, `urls.py`, `rank.py`, `sites/feed.py`, `fetch.py`, `store/snapshots.py`, `store/events.py`, `config/`, `api.py`, `cli.py`. Dependencies: `httpx`, `feedparser`, `tomlkit`.
- [ ] Unit: `parse_feed` on a saved response from each of Paul's five sites (D13). `url_key` on the 12 pairs from the handoff. `merge` and `balanced` on the five cases in §5.3.
- [ ] Unit: a site that fails, times out or sends a broken feed keeps its last good list and is marked.
- [ ] Unit: a story that left the site stays 14 days, and a story in Later stays after that (D8).
- [ ] Unit: escape codes and Rich markup in a title print as plain text (constraint 7).
- [ ] Live: `smolreader list` shows today's stories. A link on Hacker News and Lobsters appears once with both tags.
- [ ] Perf: `smolreader list` from stored files, 20 sites with 30 stories each. Fails at 0.5 s. A refresh of 20 sites fails at 10 s.

## R3. Read and save

- [ ] Files: `extract.py`, `store/drafts.py`, `writer.py` (from smolscribe `writers/file.py`), `render/`, `cli.py`. Dependencies: `pydefuddle` (D2), `jinja2`.
- [ ] Unit: each `NoArticle` reason, and the feed text when the page is blocked. A golden file for the note.
- [ ] Unit: kill the process at each step of a save and run it again. There is one file, and it is complete.
- [ ] Unit: a second save rewrites an unedited file, and adds to the end of a file with one changed byte (D9). No byte of an edited file changes.
- [ ] Live: `smolreader save <url>` on 10 real articles. Paul opens the files in Obsidian and approves them.
- [ ] Perf: time from the page response to the article for the five pages in the spike. No pass limit. The numbers go in decisions.md.

## R4. List and reader

- [ ] Files: `tui/`, themes and Smol (from smolscribe), `tests/e2e/`. Dependency: `textual`.
- [ ] Unit: `to_blocks` on headings, lists, tables, quotes, code and footnotes.
- [ ] Live: the real app in a pseudo-terminal at 80x24, 100x30 and 160x45. Refresh, open, scroll, save, open the browser, hide, add to Later. Paul approves the screenshots.
- [ ] Perf: key delay in a 10,000 word article, and in the list while `pydefuddle` reads a page of 1.1 MB. Fails at 100 ms.

## R5. Highlights and notes

- [ ] Prototype first, because this is the riskiest interaction. `j` and `k` by sentence makes a 4,000 word article about 200 key presses. Compare two variants in a spike: the sentence cursor is always on, or it appears only after `v` and `j` and `k` scroll. Paul picks one.
- [ ] Unit: mouse and key selection on bold text, links and wrapped lines give the same quote.
- [ ] Unit: an inline note in a paragraph, a list, a table and a quote does not break the block in the saved file.
- [ ] Live: highlight and note an article, quit, open it again, save. The links and callouts work in Obsidian.
- [ ] Perf: key delay with 50 highlights in a 10,000 word article. Fails at 100 ms.

## R6. Add sites

- [ ] `a` and `smolreader add <url>` find a feed from a home page or a feed address, and show 5 titles first.
- [ ] Unit: a page that names two feeds, a feed with no entries, an address that is not a site.
- [ ] Live: Paul adds 5 of his sites.
- [ ] Perf: none. It is one request.

## R7. Summary and tags

- [ ] Files: `assist.py` (from smolscribe `summary/ollama.py`).
- [ ] Unit: a fake Ollama server that is off, has no model, stops halfway, fills the context or sends a reply that does not match the schema.
- [ ] Live: Paul reads 10 summaries beside their articles and finds no invented facts.
- [ ] Perf: the reader still scrolls while a summary runs. Fails at 100 ms.

## R9. Pages with no feed

- [ ] `find_links` on 10 real pages with no feed, saved as fixtures. The right group is first on at least 7 and in the first three on all 10.
- [ ] Live: Paul adds 2 sites with no feed.
- [ ] Perf: none. It is one request.

## R8. Settings and doctor

- [ ] The settings screen changes the vault, theme, model and mascot. `smolreader doctor` checks the vault, the sites and Ollama.
- [ ] Live: a clean install on Paul's Mac with `uv tool install`.
- [ ] Perf: the app opens from stored files in under 0.5 s.
