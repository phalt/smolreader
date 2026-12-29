# Summaries and tags

smolreader can ask a model on your computer for a summary of 3 sentences or fewer, and up to 4 tags. This is optional. All the other features work without it.

![An article with a summary](screens/summary-100x30.svg)

## Set up Ollama

1. Install [Ollama](https://ollama.com).
2. Download a model, for example:

    ```sh
    ollama pull gemma4:e4b
    ```

3. In smolreader, press `c` in the list. Press `Enter` on **Model** and select the model. Press `Ctrl+S`.

## Get a summary

Press `t` in an article. The summary shows at the top, and the tags show at the end. You can read, highlight and save while the model works. Press `Esc` to stop it.

A model can make mistakes. Read the article before you use a fact from its summary.

Press `t` again to get a new summary. Your tags stay. To get new tags, remove all the tags first.

## Edit the tags

Press `T` to edit the tags. Put a space between them. This also works without Ollama.

![The line to edit the tags](screens/tags-100x30.svg)

The model gets the list of tags from your saved articles, and it uses them when they fit. So your tags stay the same from one article to the next.

## Messages

| Message | What to do |
| --- | --- |
| `No model in <path>` | Select a model in the settings. |
| `No reply from <address>` | Start Ollama, for example with `ollama serve`. |
| `No model <name> in Ollama` | Run `ollama pull <name>`, or select a different model. |
| `Too long for <name>` | The article does not fit in the context of the model. Set a larger `num_ctx`. |
| `Bad reply from <name>` | Try again, or select a different model. |

smolreader never cuts an article to make it fit.

## Change the address or the context size

These two values are only in `~/.config/smolreader/config.toml`:

```toml
[ollama]
model = "gemma4:e4b"
url = "http://localhost:11434"
num_ctx = 32768
```

`num_ctx` is the size of the context in tokens. A larger value uses more memory.

## Summarise from the terminal

```sh
smolreader save <url> --summary
```

This command gets a summary and tags, then [saves the article](saving.md#save-with-a-command). If Ollama fails, it saves the article without a summary, shows the reason and exits with code 1.
