# smolreader

A small TUI reader for RSS feeds and article sites. Personal tool for Paul's Mac. The repository is private.

Read `spec/decisions.md` first, then `spec/plan.md`. `spec/handoff.md` is the original brief. Where they differ, `decisions.md` wins.

Paul dictates. "Small reader" and "small scribe" mean smolreader and smolscribe. "Potato mode" means poteto-mode.

## Build with poteto-mode

Paul wants every build task to use the pstack `poteto-mode` skill. Only Paul can start it.

- If this thread does not have the skill yet, ask Paul to send `/pstack:poteto-mode` in it, and wait before you write code. Do not load the skill or follow its steps another way.
- When the skill is on, follow the playbook that fits the task.

## Repositories

- Write only to `phalt/smolreader`.
- `phalt/smolscribe` and `phalt/smolscribe-obsidian` are references. Copy patterns from them, and name the source commit when you copy code. Never import smolscribe.
- `phalt/pydefuddle` is a dependency. Tell Paul about a bug there. Do not fix it from here.

## Commands

- `make install` installs the project and turns on the pre-push hook in `scripts/hooks/`.
- `make check` runs ruff, ty, import-linter, a strict Zensical docs build, the docs screenshot check and pytest. CI and the pre-push hook run it. Never use `git push --no-verify`.
- `make format` formats and fixes lint.
- `uv run python -m tests.tui.screens <folder>` saves an SVG of each screen at the three sizes. Add names, such as `list-100x30`, to save only those. Add a new screen to `SCREENS` in that file.
- `make docs-media` makes the screenshots in `docs/screens/` again. The file names in that folder are the list. `make check` fails when one is out of date. To add one, run `uv run python -m tests.tui.screens docs/screens <name>-100x30`.
- `make docs-serve` serves the docs locally. `make deploy-docs` pushes them to GitHub Pages. The `deploy-docs` workflow runs it on each push to `main`.
- `uv run python -m tests.e2e.key_delay` measures the key delay in the real app.
- `tests/e2e/` runs the real command in a pseudo-terminal, with a web server on this computer.
- `uv run spikes/<name>.py` runs a throwaway spike with its own inline dependencies.
- `SETUP.md` is the one-time setup runbook for the rules of the `main` branch and the docs site on GitHub. Run it with `rundot`.

## Rules

- Section 2 of `spec/handoff.md` lists the constraints. They are more important than any feature. D9 changes constraint 2.
- Ask Paul before you add a runtime dependency that section 7 of the handoff does not list. Add a listed one in the PR that first uses it.
- Stored data is plain text only: Markdown, TOML, JSON Lines, JSON.
- Only the adapter module for a library imports that library. The import-linter contract in `pyproject.toml` enforces this. When you add an adapter, add its one import to `ignored_imports` in that contract.
- Tests never use the network. They read saved responses.
- No plugin system and no speculative features.
- Keep modules under about 300 lines.
- Verify every external API against current docs or source before you code against it.
- UI text is terse. A screen shows labels, values and key hints only. Key hints use the form `Enter: save  Esc: cancel`.
- Every TUI screen change gets screenshots of the real screens at 80x24, 100x30 and 160x45. Paul approves them before the merge.
- Every user-visible change gets a test that reads the screen or the output of the real app.
- Write docs and PR text in Simple Technical English: short sentences, active voice, one meaning per word, no em dashes.
- Docs are Zensical (`mkdocs.yml`, `docs/`). A feature PR updates the docs page for that feature. The `docs` workflow fails a PR that changes `src/` but nothing in `docs/`. Add the `no-docs` label only to a PR with no user-visible change.
- Before you commit a new or changed docs page, apply the pstack `unslop` rules to it (`/unslop`). Say in the PR body that you did.
- Commits to `main` are signed, and history stays linear.
- Put the last lines of the `make check` output in the PR body.
