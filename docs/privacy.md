# Privacy

smolreader runs on your computer. It has no account, no telemetry and no cloud service.

## What it connects to

These are the only connections that smolreader makes:

| Connection | When | What it sends |
| --- | --- | --- |
| Your sites | When the app starts, when you press `r`, and when you run `smolreader list` or `smolreader doctor`. At most one time in 10 minutes for each site. | A request for the feed. |
| The page of an article | When you open or save the article for the first time, and when you press `R`. | A request for the page. |
| A site that you add | When you press `a` or run `smolreader add`. | A request for the page and its feed. |
| Ollama | When you press `t`, use `--summary`, open the list of models, or run `smolreader doctor` with a model set. | For a summary, the article and the tags of your saved articles. The other requests send no text. |

Each request to a site has the name `smolreader` and its version. It has nothing about you, but a site can see your IP address, as with a browser.

smolreader never gets an article before you ask for it. It does not load images. When you open a saved file in Obsidian, Obsidian loads the images from the site.

`d` and `o` open an address in your browser. Your browser then connects to that site.

## Ollama

By default, smolreader connects to Ollama on your own computer, at `http://localhost:11434`. If you set `url` to a different computer, smolreader sends the articles to that computer. Your highlights and notes do not go to the model.

The model gets no tools. smolreader shows its reply as text, and does nothing else with it.

## Text from the web

An article can contain characters that control a terminal. smolreader removes them before it shows or saves the text. It opens only `http` and `https` addresses.

## Your vault

smolreader writes only the files that it makes. It replaces a file only when you did not edit it. If you edited the file, smolreader [adds text at the end](saving.md#save-again) and changes nothing else.
