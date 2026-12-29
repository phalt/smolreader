# Templates

A template sets the format of the files that you save. It is a Markdown file with [Jinja](https://jinja.palletsprojects.com/en/stable/templates/) tags.

## Make your own template

1. Make the folder:

    ```sh
    mkdir -p ~/.config/smolreader/templates
    ```

2. Copy the [default template](#the-default-template) to `~/.config/smolreader/templates/article.md.j2`.
3. Edit the copy, then press `s` on an article to see the result.

smolreader uses your file in place of the built-in template. The name must be `article.md.j2`.

Your template does not change the [section](saving.md#save-again) that smolreader adds to a file that you edited.

## Values

| Value | Type | What it is |
| --- | --- | --- |
| `title` | text | The title of the article. |
| `url` | text | The address of the article. |
| `author` | text or empty | The author, when the page names one. |
| `published` | text or empty | The date from the page. |
| `saved` | text | The date of the first save, for example `2026-12-25`. |
| `links` | list | The discussions of the article. Each one has a `name` and a `url`. |
| `summary` | text | The summary, or an empty text. |
| `model` | text | The model that wrote the summary, or an empty text. |
| `tags` | list of text | The tags, without `#`. |
| `note` | text | Your note on the article, or an empty text. |
| `highlights` | list | Your highlights, in the order of the article. |
| `article` | text | The article in Markdown, with your highlights and inline notes in it. |

Each item in `highlights` has these fields:

| Field | What it is |
| --- | --- |
| `quote` | The text that you highlighted. |
| `note` | Your inline note, or an empty text. |
| `block_id` | The ID of the paragraph, for a link such as `[[#^b-1]]`. Empty when the text is not in the article. |

## Filters

You can use the [built-in Jinja filters](https://jinja.palletsprojects.com/en/stable/templates/#list-of-builtin-filters) and these:

| Filter | What it does |
| --- | --- |
| `yaml` | Puts the text in double quotes for the frontmatter. A title with `:` or `#` stays one value. |
| `yaml_date` | Writes a date such as `2026-12-25` without quotes, and other text as `yaml` does. |
| `quote` | Puts `> ` at the start of each line. |
| `one_line` | Puts the text on one line, and stops Obsidian from reading it as Markdown. |
| `markdown_link` | Makes a Markdown link from an item in `links`. |

## Errors

A value that does not exist is an error, for example `{{ titel }}`. smolreader then shows `Cannot use the template article.md.j2` with the reason, and does not write the file. Correct the template, then press `s` again.

## The default template

```jinja
--8<-- "src/smolreader/render/templates/article.md.j2"
```

The first line imports this built-in file, which writes the list of highlights:

```jinja
--8<-- "src/smolreader/render/templates/highlights.md.j2"
```
