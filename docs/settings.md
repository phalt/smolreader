# Settings in the app

Press `c` in the list to open the settings.

![The Settings screen](screens/settings-100x30.svg)

| Key | What it does |
| --- | --- |
| `↑` `↓` | Move between the rows. |
| `Enter` | Change the row. |
| `Ctrl+S` | Save. |
| `Esc` | Go back. If you have changes that you did not save, smolreader asks first. |

**smolreader does not save your changes until you press `Ctrl+S`.** Until then, the top bar shows **Unsaved**.

| Row | What it sets |
| --- | --- |
| Vault | The folder of your Obsidian vault, or any folder. You must set it before you can [save an article](saving.md). |
| Folder | The folder in the vault for your articles. The default is `Reading`. smolreader makes it if it does not exist. |
| Theme | The [colours](themes.md) of the app. |
| Model | The Ollama model for [summaries](summary.md). |
| Mascot, Colour, Size, Item, Animation | The look of [Smol](#smol). |

When you type a path, press `Tab` to complete the name of a folder. An empty line removes the vault or the model.

The settings are in `~/.config/smolreader/config.toml`. You can also edit that file. The [config reference](config-reference.md) describes each key. smolreader writes only the values that you change, so your comments stay.

## Smol

Smol reads a book in the sidebar. Smol looks up while smolreader gets new articles, cheers when a save is done, and sleeps when there is nothing new.

![The mascot settings with the crown](screens/settings-item-100x30.svg)

Smol can be a blob, a cat or an octopus, in 9 colours and two sizes. There are 10 items to wear. A mini Smol does not show its item. To stop the movement, turn off **Animation**.

In a small window, Smol hides when the sites need the space.
