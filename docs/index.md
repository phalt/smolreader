<div class="ss-hero" markdown>

![](assets/smol-read.svg){ .ss-smol }

# smolreader

Articles in. Markdown out.
{ .ss-lede }

[Install](install.md){ .md-button .md-button--primary }
[Quick start](quickstart.md){ .md-button }
[Config reference](config-reference.md){ .md-button }

</div>

smolreader is a small terminal app that reads the sites you follow. It puts the articles from all your RSS and Atom feeds in one list. You read an article as clean text, highlight it and write notes. Then you save it as a Markdown file in your Obsidian vault.

![The list of articles from four sites](screens/list-100x30.svg)

There is no account and no telemetry. [Privacy](privacy.md) lists the connections that smolreader makes.

## What it does

- Shows each article one time, also when more than one of your sites links to it.
- [Finds the feed](sites.md) of a site from its address.
- Shows the [article as text](reading.md), without the menus of the page.
- Highlights text with the keys or the mouse, and keeps your [notes](notes.md) beside the article.
- [Saves the article](saving.md) with your highlights and notes. It never changes the text that you write in the file.
- Writes a [summary and tags](summary.md), if you use a local Ollama model.

smolreader keeps its data as Markdown, TOML and JSON. There is no database.

To start, [install smolreader](install.md). Then follow the [quick start](quickstart.md).
