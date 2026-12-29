# Doctor

`smolreader doctor` checks your settings, your vault, each site and Ollama. Run it when something does not work.

```sh
smolreader doctor
```

```text
✓ Config       ~/.config/smolreader/config.toml
✓ Theme        Catppuccin Mocha
✗ Vault        Not a folder: ~/Documents/My Vault
               Press c in smolreader
✓ Hacker News  30 articles
✓ Lobsters     25 articles
- Ollama       No model
               Press c in smolreader
```

| Mark | What it means |
| --- | --- |
| `✓` | The check passed. |
| `-` | You did not set this up. Vault and Ollama are optional until you save or summarise. |
| `✗` | A problem. The line below tells you how to correct it. |

The command exits with code 1 if there is a `✗`.

## The checks

| Check | Problem | Fix |
| --- | --- | --- |
| Config | `config.toml` has an error. | Edit the file. The message names the key. |
| Theme | The theme does not exist, or its file has an error. | Select a different [theme](themes.md), or correct the file. |
| Vault | The vault or its folder is not a folder, or smolreader cannot read it or write in it. | Set **Vault** in the [settings](settings.md). On a Mac, also check that your terminal app can use the folder, in System Settings > Privacy & Security > Files and Folders. |
| Sites | `sites.toml` has an error. | Edit the file. The message names the [site and the key](sites.md#edit-your-sites). |
| Each site | The feed did not reply, or it is not a feed. | Check the address in `sites.toml`, or try again later. |
| Ollama | Ollama does not run, or does not have your model. | Run `ollama serve`, or `ollama pull` with the name of the model. |

Doctor asks each site for its articles, but at most one time in 10 minutes. If smolreader asked a site a short time ago, you see the result of that time.

Doctor does not write in your vault.
