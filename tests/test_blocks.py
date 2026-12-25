from smolreader.blocks import to_blocks

ARTICLE = """\
# Title
Text on
two lines.

[^1]: https://note.example

- one

- two
	- deep


> quote
>
> more

| A | B |
| --- | --- |
| 1 | 2 |

```python
a = 1

b = 2
```

---

<iframe src="https://v.example"></iframe>

    indented
"""


def test_each_kind_of_block():
    assert [(block.number, block.kind, block.source) for block in to_blocks(ARTICLE)] == [
        (1, "heading", "# Title"),
        (2, "paragraph", "Text on\ntwo lines."),
        (3, "list", "- one\n\n- two\n\t- deep"),
        (4, "quote", "> quote\n>\n> more"),
        (5, "table", "| A | B |\n| --- | --- |\n| 1 | 2 |"),
        (6, "code", "```python\na = 1\n\nb = 2\n```"),
        (7, "rule", "---"),
        (8, "html", '<iframe src="https://v.example"></iframe>'),
        (9, "code", "    indented"),
    ]


def test_the_positions_are_lines_of_the_article():
    lines = ARTICLE.split("\n")
    blocks = to_blocks(ARTICLE)
    assert all("\n".join(lines[block.start : block.end]) == block.source for block in blocks)
    in_blocks = {line for block in blocks for line in range(block.start, block.end)}
    assert [line for number, line in enumerate(lines) if number not in in_blocks and line] == [
        "[^1]: https://note.example"
    ]


def test_an_unusual_line_separator_does_not_move_the_positions():
    first, second = to_blocks("one\u2028still one\n\ntwo")
    assert (first.source, second.source) == ("one\u2028still one", "two")


def test_no_text_has_no_blocks():
    assert to_blocks("") == []
