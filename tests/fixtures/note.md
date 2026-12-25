---
title: "The \"real\" limit: writes"
url: "https://sqlite.example.org/enough"
author: "Jo Bloggs"
published: 2026-12-23
saved: 2026-12-24
tags: ["sqlite", "databases"]
source: smolreader
---

[Hacker News](https://news.ycombinator.com/item?id=1) · [Lobsters](https://lobste.rs/s/abc)

## Summary

> Written by gemma4:e4b. Most small services never outgrow one file.
> So keep it.

## Notes

Same limit as our session files.

## Highlights

- boring [[#^b-1|Go to text]]
- Writes from many machines are the real limit. [[#^b-1|Go to text]]
	- Note: Steal this.
- No server. [[#^b-3|Go to text]]
	- Note: Two lines
	  of note.

	  And more.
- The best tool is the one you know. [[#^b-4|Go to text]]
	- Note: True.
- fast [[#^b-5|Go to text]]
	- Note: How fast?
- db.execute("PRAGMA x") [[#^b-6|Go to text]]
	- Note: Try this.

## Article

I have shipped the same **==boring==** database for nine years. ==Writes from many machines are the real limit.== ^b-1

> [!note] Writes from many machines are the real limit.
> Steal this.

## What it does

- One file that you can copy.
- ==No server.==

^b-3

> [!note] No server.
> Two lines
> of note.
>
> And more.

> ==The best tool is the one you know.==
>
> Know it well.
> ^b-4

> [!note] The best tool is the one you know.
> True.

| Size | Reads |
| --- | --- |
| 1 GB | ==fast== |

^b-5

> [!note] fast
> How fast?

```python
db.execute("PRAGMA x")

db.close()
```

^b-6

> [!note] db.execute("PRAGMA x")
> Try this.

The end. [^1]

[^1]: https://note.example
