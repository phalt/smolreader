<p align="center">
  <img src="docs/assets/smol-read.svg" alt="Smol, the smolreader mascot, reading a book" width="120">
</p>

<h1 align="center">smolreader</h1>

<p align="center">
  <strong>Feeds in. Markdown out.</strong>
</p>

<p align="center">
  A tiny terminal app that reads the sites you follow as clean text,<br>
  and keeps your highlights and notes in a Markdown file.
</p>

<p align="center">
  <a href="https://phalt.github.io/smolreader/">Docs</a> ·
  <a href="#install">Install</a> ·
  <a href="#report-a-bug">Report a bug</a>
</p>

<p align="center">
  <img src="docs/screens/article-notes-100x30.svg" alt="An article with a highlight, an inline note, a summary and tags">
</p>

## Install

You need [uv](https://docs.astral.sh/uv/). uv downloads Python 3.14 if you do not have it.

```sh
uv tool install git+https://github.com/phalt/smolreader
```

Then add a site, start the app, and follow the [quick start](https://phalt.github.io/smolreader/quickstart/):

```sh
smolreader add lobste.rs
smolreader
```

smolreader is made for macOS. The tests run on Linux.

To get a new version, run `uv tool upgrade smolreader`.

## How it works

**Follow.** Press `a` and give the address of a site. smolreader finds the RSS or Atom feed of the site. One list shows the articles of all your sites. An article that is on two sites shows once.

<img src="docs/screens/list-100x30.svg" alt="The list of articles, with the sites at the side">

**Read.** Press `Enter`. smolreader gets the page and shows the article as clean text. When it cannot read a page, press `o` to open the page in your browser.

**Mark.** Highlight the text and write notes, with the mouse or with keys:

| Key | What it does |
| --- | --- |
| `v` | Show a cursor. `j` and `k` move it by sentence. |
| `h` | Highlight the sentence. On a highlight, remove it. |
| `i` | Write a note on that text. |
| `n` | Write a note for the whole article. |
| `l` | Put the article in Later, or take it out. |
| `?` | Show all the keys. |

**Summarise.** Press `t` to get [a summary and tags](https://phalt.github.io/smolreader/summary/) from a local [Ollama](https://ollama.com) model. Every other feature works without Ollama.

<img src="docs/screens/summary-100x30.svg" alt="An article with a summary at the top">

**Save.** Press `s`. smolreader writes a Markdown note to your Obsidian vault, or to a different folder. When you edit that file and save the article again, smolreader adds the new notes at the end and changes nothing else.

## What you keep

The note has the full article, so you keep the text when the site removes the page. A shortened example:

```markdown
---
title: "Why SQLite is enough for most things"
url: "https://sqlite.example/enough"
author: "Jo Bloggs"
published: 2026-12-23
saved: 2026-12-25
tags: ["sqlite", "databases"]
source: smolreader
---

## Notes

Same limit as our session files.

## Highlights

- Writes from many machines are the real limit. [[#^b-1|Go to text]]
	- Note: Steal this for the queue design.

## Article

I have shipped the same boring database for nine years. ==Writes from many machines are the real limit.== Reads never were. ^b-1

> [!note] Writes from many machines are the real limit.
> Steal this for the queue design.
```

A [template](https://phalt.github.io/smolreader/templates/) sets the layout of the note.

## Features

- **Private.** There is no account and no telemetry. smolreader contacts only your sites, the pages that you open, and your Ollama address. See [Privacy](https://phalt.github.io/smolreader/privacy/).
- **Plain files.** Your sites, settings and notes are text files that you can edit. There is no database. See [Files](https://phalt.github.io/smolreader/files/).
- **Few requests.** smolreader asks each site at most once in 10 minutes. It gets an article only when you open or save it.
- **Themes.** Select a [theme](https://phalt.github.io/smolreader/themes/) or make your own. The theme files also work in [smolscribe](https://github.com/phalt/smolscribe).
- **Commands for scripts.** `smolreader list --json` prints the articles, and `smolreader save <url>` saves one. See [Commands](https://phalt.github.io/smolreader/cli/).

## Meet Smol

Smol is the mascot, and reads a book beside your list. In the settings, you can make Smol a blob, a cat or an octopus. You can also change the colour and add an item, such as a crown.

<img src="docs/screens/settings-item-100x30.svg" alt="The settings, with a list of items for Smol to wear">

## Report a bug

First, run `smolreader doctor`. It checks your settings, your vault, each site and Ollama, and tells you how to correct a problem.

If the problem stays, [open an issue](https://github.com/phalt/smolreader/issues/new). Give the steps that cause the problem, and the output of `smolreader --version` and `smolreader doctor`. If one article looks wrong, give its address.

## Contribute

smolreader is a small personal tool. Open an issue before you start a large change or add a dependency.

You need [uv](https://docs.astral.sh/uv/) and `make`:

```sh
git clone https://github.com/phalt/smolreader
cd smolreader
make install
uv run smolreader
```

| Command | What it does |
| --- | --- |
| `make check` | Runs lint, the type check and the tests. CI and the pre-push hook run this. |
| `make format` | Formats the code. |

[AGENTS.md](AGENTS.md) has the project rules.

## Licence

MIT. See [LICENSE](LICENSE).
