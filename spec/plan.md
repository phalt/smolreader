# v1 build plan

This plan turns [handoff.md](handoff.md) and [decisions.md](decisions.md) into PRs. Each PR is one change with its own proof. Check a box only with evidence: a test, a command and its output, or a recording.

"Live" means a run on Paul's Mac.

## Order

| PR | Change | Needs | Paul reviews before merge |
| --- | --- | --- | --- |
| R0 | Repository, checks, spec | none | yes |
| R1 | Live site spike | none | no |
| R2 | Feeds, duplicates, order, `smolreader list` | R1 | no |
| R3 | Read and save, no model | R0 | the saved files |
| R4 | List and reader screens, Smol | R2, R3 | yes, screens |
| R5 | Highlights and notes | R4 | yes, keys and screens |
| R6 | Add sites in the app | R4 | yes, screens |
| R7 | Summary and tags | R5 | yes, screens and summaries |
| R8 | Settings and doctor | R7 | yes, screens |
| R9 | Get an article again, remove old drafts | R7 | yes, screens |

### Work in parallel

Paul said go on 2026-12-25 and asked for parallel work. Each row is one thread and one PR. A thread edits only its own files.

| Part | Files | Can start |
| --- | --- | --- |
| R2a. Shared parts | `model.py`, `urls.py`, `fetch.py`, `text.py`, `paths.py`, `store/files.py` | first |
| R2b. Feeds and the list | `sites/`, `rank.py`, `store/snapshots.py`, `store/events.py`, `config/sites.py`, `api.py` | after R2a |
| R3. Read and save | `extract.py`, `blocks.py`, `writer.py`, `render/`, `store/drafts.py`, `store/saves.py`, `config/file.py` | after R2a |
| R4a. Themes and Smol | `config/themes.py`, `tui/theme.py`, `tui/widgets/` | now |
| R5a. Highlight prototype | `spikes/` only | now |
| R7a. The Ollama client | `assist.py` | after R2a |
| R4b. List and reader screens | `tui/` | after R2b, R3 and R4a |

`pyproject.toml`, `uv.lock`, `cli.py` and `api.py` are shared. Add only your own lines, and merge `main` before you push. If `uv.lock` conflicts, take the version from `main` and run `uv lock`. A thread that needs a change in the files of another part asks that thread.

Paul can use the app every day after R4: refresh, read, save. The plan was to use it for a week before R7. Paul chose to skip that wait (2026-12-26).

## R0. Repository

- [x] `main` exists and is the default branch. The repository is private.
- [x] `make check` passes: ruff, ty, import-linter, pytest. The import contract fails on a probe `import httpx`.
- [x] `uv run smolreader --version` prints `smolreader 0.0.0`.
- [x] CI is green on the PR (PR 1).

## R1. Live site spike

- [x] `uv run spikes/live_sites.py` answers the four questions in handoff §9. See the grounding table.
- [x] Paul's blog (D13).

## R2. Feeds and the list

- [x] Files: the R2a and R2b rows in the table above, `api.py` and `cli.py`. Dependencies: `httpx`, `feedparser`, `tomlkit`.
- [x] Unit: `parse_feed` on a saved response from each of Paul's four sites (D13). `url_key` on the 12 pairs from the handoff. `merge` and `balanced` on the five cases in §5.3.
- [x] Unit: a site that fails, times out or sends a broken feed keeps its last good list and is marked.
- [x] Unit: a story that left the site stays 14 days, and a story in Later stays after that (D8). A blog with only old posts shows them in its own row, not in All (D14).
- [x] Unit: escape codes and Rich markup in a title print as plain text (constraint 7).
- [x] Live: `smolreader list` shows today's stories. A link on Hacker News and Lobsters appears once with both tags.
- [x] Perf: `smolreader list` from stored files, 20 sites with 26 stories each, fails at 0.5 s. Measured 0.30 s (median of 8 runs) in a cloud session, with the start of Python included.
- [ ] Perf on Paul's Mac: the same list, and a refresh of his sites. A refresh fails at 10 s.

## R3. Read and save

- [x] Files: `extract.py`, `store/drafts.py`, `writer.py` (from smolscribe `writers/file.py`), `render/`, `cli.py`. Dependencies: `pydefuddle` (D2), `jinja2`, `markdown-it-py` (D17).
- [x] Unit: each `NoArticle` reason, and the feed text when the page is blocked. A golden file for the note.
- [x] Unit: kill the process at each step of a save and run it again. There is one file, and it is complete.
- [x] Unit: a second save rewrites an unedited file, and adds to the end of a file with one changed byte (D9). No byte of an edited file changes.
- [x] Live: `smolreader save <url>` on 12 real articles. Paul approved the files (2026-12-25).
- [x] Perf: time from the page response to the article for the five pages in the spike. No pass limit. The numbers go in decisions.md.

## R4. List and reader

- [x] Files: `tui/`, themes and Smol (from smolscribe), `tests/e2e/`. Dependency: `textual`.
- [x] The screens match `smolreader-mock.png` at 80 columns, with the Later and Notes rows added. `/` filters the titles (D15).
- [x] Unit: `to_blocks` on headings, lists, tables, quotes, code and footnotes.
- [x] Live: the real app in a pseudo-terminal at 80x24, 100x30 and 160x45. Refresh, open, scroll with `j` and `k` (D19), save, open the browser, hide, add to Later.
- [x] Paul approves the screenshots (2026-12-26, PR 11).
- [x] Perf: key delay in a 10,000 word article, and in the list while `pydefuddle` reads a page of 1.1 MB. Fails at 100 ms.

## R5. Highlights and notes

- [x] Prototype: PR 3 compared a cursor that is always on with one that `v` shows. Paul chose `v` (D19).
- [x] Unit: each key in D19, in each state: no cursor, cursor, selection.
- [x] Unit: only a cursor move with `j` or `k` scrolls the text. In the spike, the start of a selection after `Space` moved the text by 3 or 4 lines. Do not copy that part.
- [x] Unit: mouse and key selection on bold text, links and wrapped lines give the same quote.
- [x] Unit: an inline note in a paragraph, a list, a table and a quote does not break the block in the saved file.
- [x] Live: highlight and note an article, quit, open it again, save. The links and callouts work in Obsidian 1.15.1 on Linux, for a note in a paragraph, a list, a quote, a table and a code block.
- [x] Paul approves the screenshots (2026-12-26, PR 14).
- [x] Perf: key delay with 50 highlights in a 10,000 word article. Fails at 100 ms. The slowest key with a highlight is `h`: 29 ms (D22).

## R6. Add sites

- [x] `a` and `smolreader add <url>` find a feed from a home page or a feed address, and show 5 titles first.
- [x] Unit: a page that names two feeds, a feed with no entries, a page with no feed, an address that is not a site.
- [x] Paul approves the screenshots (2026-12-26, PR 12).
- [ ] Live: Paul adds his four sites and one new blog.
- [x] Perf: none. It is one request.

## R7. Summary and tags

- [x] Files: `assist.py` (from smolscribe `summary/ollama.py`), `tui/screens/summary.py`, `tests/ollama.py`.
- [x] Unit: a fake Ollama server that is off, has no model, stops halfway, fills the context or sends a reply that does not match the schema.
- [x] The open point of D18: after you edit the saved file, the dated section gets a new summary and new tags (D24).
- [x] Unit: `t`, `T` and `Esc` in each state: no Ollama, a request that runs, a summary that is there, tags that you edited (`tests/tui/test_summary.py`). One test does this in the real app, at three sizes.
- [x] Unit: a save after you edited the file adds the new summary and tags once, and changes no other byte. A record in `saves.jsonl` from before R7 still works (`tests/test_writer.py`).
- [x] Paul approves the screenshots (2026-12-26, PR 15).
- [x] Paul reads 10 summaries beside their articles and finds no invented facts. Paul approved 14 from `gemma4:e4b` (2026-12-26, PR 15). They come from a cloud session, not from Paul's Mac.
- [x] Perf: the reader still scrolls while a summary runs. Fails at 100 ms. `j` in 10,032 words, while the fake Ollama sends 50 tokens a second: median 8 ms, worst 10 ms, 20 keys, in a cloud session.

## R8. Settings and doctor

- [x] The settings screen changes the vault, theme, model and mascot. `smolreader doctor` checks the vault, the sites and Ollama. The real app does this in `tests/e2e/test_settings.py`, at three sizes, and in `tests/e2e/test_doctor.py`. Both also ran with Ollama 0.40.26 in a cloud session.
- [x] Paul approves the screenshots (2026-12-26, PR 16).
- [ ] Live: a clean install on Paul's Mac with `uv tool install`.
- [x] Perf: the app opens from stored files in under 0.5 s. Measured 0.43 s with 4 sites and 120 articles (median of 11 runs) in a cloud session. With 20 sites and 520 articles it is 0.49 s, and the slowest run is 0.52 s (D26).

## R9. Get an article again, and old drafts

R3 did not build these two parts of §4 and §5.4. D25 has the rules.

- [x] Unit: a highlight goes with its quote, also when the quote is there two times or not at all (`tests/test_highlights.py`).
- [x] Unit: a crash between the write of the article and the write of the highlights, and a save after `R` with an edited and an unedited file (`tests/test_again.py`).
- [x] Unit: each thing that keeps an old draft, and a crash in a removal (`tests/test_old_drafts.py`).
- [x] The real app at three sizes: `R`, a page that can be another one, `Not found`, save, and a start with an old draft.
- [x] Live: `R` removes the menu from the oss-security article, from a cloud session.
- [x] Paul approves the screenshots (2026-12-26, PR 17).
