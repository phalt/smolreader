"""The colours of each kind of block and of the marks in it."""

from rich.style import Style

from smolreader.prose import Look, Prose
from smolreader.tui.theme import colors


def prefix_style(kind: str) -> Style:
    return Style(color=colors.speaker if kind == "note" else colors.dim)


def style_of(prose: Prose) -> Style:
    match prose.kind:
        case "label":
            return Style(color=colors.success, bold=True)
        case "heading":
            return Style(color=colors.accent, bold=True)
        case "quote":
            return Style(color=colors.muted, italic=True)
        case "note":
            return Style(color=colors.speaker, italic=True)
        case "tags":
            return Style(color=colors.success)
        case "code":
            return Style(color=colors.accent_light)
        case _:
            return Style(color=colors.foreground)


def look_of(look: Look, url: str) -> Style:
    match look:
        case "bold":
            return Style(bold=True)
        case "italic":
            return Style(italic=True)
        case "strike":
            return Style(strike=True)
        case "code":
            return Style(color=colors.accent_light)
        case "image":
            return Style(color=colors.dim, link=url or None)
        case "link":
            return Style(underline=True, link=url or None)
