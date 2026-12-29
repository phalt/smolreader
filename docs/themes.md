# Themes

smolreader has 7 themes. You can also [add your own](#add-your-own-theme).

Press `c` in the list, then press `Enter` on **Theme**. The colours change as you move in the list. Press `Enter` to select a theme, then `Ctrl+S` to save it.

![The theme list with Tokyo Night](screens/settings-theme-100x30.svg)

## Built-in themes

| Theme | Name in the config | Look |
| --- | --- | --- |
| Catppuccin Mocha | `catppuccin-mocha` | Dark. The default. |
| Catppuccin Macchiato | `catppuccin-macchiato` | Dark, a little lighter than Mocha. |
| Catppuccin Frappé | `catppuccin-frappe` | Dark, a little lighter than Macchiato. |
| Catppuccin Latte | `catppuccin-latte` | Light. |
| Rosé Pine | `rose-pine` | Dark. |
| Tokyo Night | `tokyo-night` | Dark. |
| smolscribe classic | `classic` | Almost black. |

## Add your own theme

A theme is a TOML file in `~/.config/smolreader/themes/`. The format is the same as in [smolscribe](https://docs.smolscribe.dev/themes/), so one file works in both apps.

1. Make the folder:

    ```sh
    mkdir -p ~/.config/smolreader/themes
    ```

2. Add a file, for example `gruvbox.toml`:

    ```toml
    --8<-- "docs/examples/gruvbox.toml"
    ```

3. Select your theme at the end of the theme list, then press `Ctrl+S`.

The file name can have letters, digits, `-` and `_`. It cannot be the name of a built-in theme. In the config, the name of the theme is the file name without `.toml`.

### Change only a few colours

Each key is optional. smolreader takes a missing colour from the `base` theme. This example is Catppuccin Latte with a blue accent:

```toml
label = "Latte blue"
base = "catppuccin-latte"
accent = "#1e66f5"
```

### Theme keys

Write each colour as `#` and 6 hex digits, for example `"#d3869b"`.

| Key | What it sets |
| --- | --- |
| `label` | The name in the theme list. The default is the file name. |
| `base` | The built-in theme to start from. The default is `catppuccin-mocha`. |
| `dark` | `true` or `false`. Use `false` for a light theme. The default comes from `base`. |
| `background` | The background of each screen. |
| `surface` | The background of windows, such as the help screen. |
| `panel` | Lines between the panels, text boxes and the selected site. |
| `foreground` | Text. |
| `muted` | Labels and key hints. |
| `dim` | Ages, articles that you read, and the descriptions of images. |
| `accent` | The selected row, headings in an article, and borders. |
| `rec` | Errors. |
| `bookmark` | Highlights, and the headings in the notes panel. |
| `speaker` | A selection and inline notes. |
| `warning` | The **Unsaved** mark. |
| `success` | The tags of your sites, and labels such as **Summary**. |
| `people` | smolreader does not use it. smolscribe does. |

Smol has the same colour in every theme. To change it, see [Smol](settings.md#smol).

### If a theme is not in the list

If a theme file has an error, the theme is not in the list. smolreader shows the file and the reason:

```text
/Users/paul/.config/smolreader/themes/gruvbox.toml: 'accent' must be a colour such as '#cba6f7', got 'purple'
```

If smolreader cannot use the theme in your config, it uses Catppuccin Mocha. It does not change your config.
