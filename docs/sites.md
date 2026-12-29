# Add sites

smolreader reads RSS and Atom feeds. It cannot follow a site that has no feed, but you can [save one article](saving.md#save-with-a-command) from any site.

## Add a site in the app

Press `a` in the list. Type the address of the site or of its feed, and press `Enter`. You can leave out `https://`.

![The Add site screen with the titles of a feed](screens/add-found-100x30.svg)

| Key | What it does |
| --- | --- |
| `Enter` | Find the feed. After that, add the site. |
| `Tab` | Show the next feed, when the page names more than one. |
| `↑` `↓` | Move between the address, the name and the tag. |
| `Esc` | Cancel. |

The **tag** has at most 3 characters. The list shows it beside each article from the site.

If a page names many feeds, smolreader shows at most 10 of them.

### If smolreader does not find the feed

| Message | What to do |
| --- | --- |
| `No feed found` | The page does not name a feed. Look for the feed address on the site, and type that. |
| `Already added: <name>` | You follow this feed. To add a different feed of the same site, type the address of that feed. |
| `Not a web address` | Correct the address. |

## Add a site with a command

```sh
smolreader add paulwrites.software
```

```text
Name  Paul Writes Software
Tag   PWS
Feed  https://paulwrites.software/feed.xml

I'm making a game!
My Terminal demos are real now
My tools have proper widgets now
My diagrams are nicer now thanks to Pele
Markdown files that execute

Add? [Y/n]:
```

If the page names other feeds, the command prints their addresses.

## Edit your sites

smolreader keeps your sites in `~/.config/smolreader/sites.toml`. Edit this file to change the order of the sites, change a name, or remove a site. Then start smolreader again.

```toml
[[site]]
id = "hn"
name = "Hacker News"
tag = "HN"
url = "https://news.ycombinator.com/rss"

[[site]]
id = "lobsters"
name = "Lobsters"
tag = "L"
url = "https://lobste.rs/rss"

[[site]]
id = "bubbles"
name = "Bubbles"
tag = "B"
url = "https://bubbles.town/feed"

[[site]]
id = "paul-writes"
name = "Paul Writes"
tag = "PW"
url = "https://paulwrites.software/feed.xml"
limit = 10
```

| Key | What it is |
| --- | --- |
| `id` | A short name with only `a-z`, `0-9` and `-`. Each site must have a different one. You use it in `smolreader list --site`. |
| `name` | The name in the sidebar. |
| `tag` | At most 3 characters. |
| `url` | The address of the feed, not of the home page. |
| `limit` | Optional. The most articles to read from the feed. The default is 30. |

When you add a site in the app, smolreader writes it at the end of this file. It does not change your comments or your order.

If the file has an error, smolreader does not start. It shows the number of the site and the key to correct:

```text
/Users/paul/.config/smolreader/sites.toml: site 2: tag 'LOBS' has more than 3 characters
```

## How often smolreader asks a site

smolreader asks your sites for new articles when it starts and when you press `r`. It asks each site at most one time in 10 minutes. If a site asks for a longer wait, smolreader waits for up to one day.

When a site does not reply, its last good list stays. The sidebar shows `!` beside the name. Select the site to see the reason in the top bar.

![A site with an error in the top bar](screens/sites-100x30.svg)
