---
hide:
  - navigation
---

# Config reference

Every key in `~/.config/smolreader/config.toml`. You can change most of them [in the app](settings.md). Your sites are in a different file, [`sites.toml`](sites.md#edit-your-sites).

You can start without this file. Each key is optional. An example:

```toml
vault = "~/Documents/My Vault"
folder = "Reading"
theme = "catppuccin-mocha"

[ollama]
model = "gemma4:e4b"
url = "http://localhost:11434"
num_ctx = 32768

[mascot]
body = "cat"
colour = "mauve"
size = "normal"
item = "crown"
animate = true
```

If a key is unknown, or a value is not correct, smolreader shows the name of the key. It uses the default settings until you correct the file, and it does not write to the file.

## Top level

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `vault` | full path, can start with `~` | none | Your Obsidian vault, or any folder. Without it, you can read but not [save](saving.md). |
| `folder` | path in the vault | `"Reading"` | Where the files go in the vault. |
| `theme` | text | `"catppuccin-mocha"` | A [built-in theme](themes.md#built-in-themes), or the file name of [your own](themes.md#add-your-own-theme) without `.toml`. |

## `[ollama]`

For [summaries and tags](summary.md). `url` and `num_ctx` are only in this file, not in the app.

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `model` | text | none | The name of the model. Without it, `t` does not work. |
| `url` | `http` or `https` address | `"http://localhost:11434"` | The address of Ollama. |
| `num_ctx` | whole number above 0 | `32768` | The size of the context in tokens. |

## `[mascot]`

For [Smol](settings.md#smol).

| Key | Values | Default |
| --- | --- | --- |
| `body` | `"blob"`, `"cat"`, `"octopus"` | `"blob"` |
| `colour` | `"mauve"`, `"pink"`, `"red"`, `"peach"`, `"yellow"`, `"green"`, `"teal"`, `"blue"`, `"lavender"` | `"mauve"` |
| `size` | `"normal"`, `"mini"` | `"normal"` |
| `item` | `"none"`, `"sprout"`, `"bow"`, `"scarf"`, `"headphones"`, `"sunglasses"`, `"party_hat"`, `"mushroom_cap"`, `"santa_hat"`, `"crown"`, `"wizard_hat"` | `"none"` |
| `animate` | `true`, `false` | `true` |
