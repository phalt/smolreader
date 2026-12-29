# Quick start

Follow these steps to read an article and save it. First, [install](install.md) smolreader.

## 1. Add a site

Run `smolreader`, then press `a`. Type the address of a site, for example `news.ycombinator.com`, and press `Enter`.

smolreader finds the feed and shows its first 5 titles. You can change the name and the tag. Press `Enter` to add the site.

![The Add site screen with the titles of a feed](screens/add-found-100x30.svg)

## 2. Read an article

Press `Right` to go to the articles. Move with `j` and `k`, and press `Enter` to read.

![An article with a highlight, notes and a summary](screens/article-notes-100x30.svg)

| Key | What it does |
| --- | --- |
| `j` `k` | Scroll. |
| `Space` | Go to the next page. |
| `Esc` | Go back to the list. |
| `?` | Show all the keys. |

## 3. Highlight a sentence

Press `v` to show the cursor. Move it with `j` and `k`, then press `h` to highlight the sentence. To write a note on the sentence, press `i`. To write a note on the article, press `n`.

Press `Esc` when the note is done. smolreader keeps your notes as you type.

## 4. Set your vault

Go back to the list and press `c`. Press `Enter` on **Vault**, type the path of your vault, and press `Enter` again. Press `Ctrl+S` to save, then `Esc`.

![The Settings screen](screens/settings-100x30.svg)

## 5. Save the article

Press `s` on the article. smolreader writes a Markdown file in the `Reading` folder of your vault. The file has the article, your highlights and your notes.

## Next steps

- [Add more sites](sites.md)
- [Get a summary from Ollama](summary.md)
- [Change the format of the file](templates.md)
- [Select a theme](themes.md)
