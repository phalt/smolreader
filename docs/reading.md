# Read an article

Press `Enter` on an article to read it. smolreader gets the page, removes the parts that are not the article, such as menus, and shows the text. Some menus can remain. While the article loads, the screen shows the step that runs and its time. An image shows as its description, for example `[image: A server on a shelf]`.

![The end of an article, with a quote, a table and code](screens/article-end-100x30.svg)

| Key | What it does |
| --- | --- |
| `j` `k` or `↑` `↓` | Scroll. |
| `Space` `PgUp` | Go to the next or the previous page. |
| `g` `G` | Go to the start or the end. |
| `v` `h` `i` `n` | [Highlight text and write notes](notes.md). |
| `t` `T` | [Get a summary, edit the tags](summary.md). |
| `R` | [Get the page again](#get-the-page-again). |
| `s` | [Save the article](saving.md) in your vault. |
| `l` | Put the article in **Later**, or take it out. |
| `d` `o` | Open the discussion or the page in your browser. |
| `e` | Open the saved file in `$VISUAL` or `$EDITOR`. |
| `?` | Show all the keys. |
| `Esc` | Stop the last thing that you started, for example a selection. If there is nothing to stop, go back to the list. |

smolreader keeps a copy of each article that you open, so the next time it opens without a request to the site. [Files](files.md#old-articles) tells you when smolreader deletes a copy.

## If smolreader cannot read the page

The screen shows the reason. Press `R` to try again, or `o` to open the page in your browser.

| Message | What it means |
| --- | --- |
| `No reply` | The site did not reply in 20 seconds, or the address does not work. |
| `Blocked` | The site refused the request. |
| `Page too big` | The page is larger than 5 MB. |
| `Not a web page` | The address is a different type of file, for example a PDF. |
| `Cannot read the page` | smolreader could not get an article from the page. |
| `No article text` | The page has almost no text. Videos and login pages often do this. |

If the page does not work but the feed has the text of the article, smolreader shows the text from the feed.

## Get the page again

Press `R` to get the page again, for example after the author changed it. Your notes, summary and tags stay. Each highlight moves with its text.

If the new text does not have the text of a highlight, the panel shows that highlight below **Not found**. smolreader does not delete it.

![A highlight that is not in the new text](screens/refetch-not-found-100x30.svg)

Sometimes a site replies with a login page or a bot check. If the new text has less than half of the words, or a different title, smolreader keeps the old text and asks you. Press `R` again to use the new text, or `Esc` to keep the old text.

![smolreader asks before it replaces the text](screens/refetch-doubtful-100x30.svg)

The file in your vault changes only when you press `s`.
