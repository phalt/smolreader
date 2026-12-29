# Save an article

Press `s` in the list or in an article. smolreader writes one Markdown file in your vault. The name has the date and the title, for example `2026-12-25 Why SQLite is enough for most things.md`.

First, set **Vault** in the [settings](settings.md). The files go in the `Reading` folder of the vault, unless you change **Folder**.

## What is in the file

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

[Hacker News](https://hn.example/item/1) · [Lobsters](https://lobsters.example/item/1)

## Summary

> Written by gemma4:e4b. Most small services never outgrow one SQLite file. The author runs three products on it and lists where it broke.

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

The file always has the full article, because pages can disappear from the web. An image stays a link to the site.

In Obsidian, **Go to text** goes to the highlight in the article. An inline note shows as a callout below its paragraph.

To change this format, make your own [template](templates.md).

## Save again

Press `s` again after you add a highlight, a note, a summary or tags.

- If you did not edit the file, smolreader writes it again with your new notes in place.
- If you edited the file, smolreader adds a section at the end with only the new notes. It does not change your text.

The section looks like this:

```markdown
## Added 2026-12-29

### Notes

This also applies to our session files.
```

After smolreader adds a section, it only adds to the end of that file.

If you moved or deleted the file, smolreader makes a new one.

## Save with a command

```sh
smolreader save https://paulwrites.software/some-article
```

The command prints the path of the file. It works with any article on the web, also from a site that you do not follow. Add `--summary` to get a [summary and tags](summary.md) first.
