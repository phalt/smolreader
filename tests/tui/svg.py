"""Draws the half-blocks and lines of a Textual SVG as shapes, because a fallback font leaves gaps between them.

A smaller copy of smolscribe `tests/tui/svg.py` at 46ad055.
"""

import re

FILL = re.compile(r"\.(?P<cls>[\w-]+) \{[^}]*?fill: (?P<fill>#[0-9a-fA-F]{6})")
LINE = re.compile(
    r'<clipPath id="(?P<line>[\w-]+-line-\d+)">\s*<rect x="[\d.]+" y="(?P<y>[\d.]+)" [^>]*height="(?P<h>[\d.]+)"'
)
# The left, top, width and height of each character, as parts of its cell.
SHAPES = {"▀": (0.0, 0.0, 1.0, 0.5), "▄": (0.0, 0.5, 1.0, 0.5), "│": (0.45, 0.0, 0.1, 1.0)}
TEXT = re.compile(
    r'<text class="(?P<cls>[\w-]+)" x="(?P<x>[\d.]+)" y="[\d.]+" textLength="(?P<w>[\d.]+)" '
    r'clip-path="url\(#(?P<line>[\w-]+-line-\d+)\)">(?P<chars>[' + "".join(SHAPES) + r"]+)</text>"
)


def glyphs_to_shapes(svg: str) -> str:
    fills = {m["cls"]: m["fill"] for m in FILL.finditer(svg)}
    lines = {m["line"]: (float(m["y"]), float(m["h"])) for m in LINE.finditer(svg)}

    def shapes(m: re.Match[str]) -> str:
        top, height = lines[m["line"]]
        width = float(m["w"]) / len(m["chars"])
        out = ""
        for i, ch in enumerate(m["chars"]):
            left, down, w, h = SHAPES[ch]
            x, y = float(m["x"]) + (i + left) * width, top + down * height
            out += (
                f'<rect fill="{fills[m["cls"]]}" x="{x:g}" y="{y:g}" '
                f'width="{w * width:g}" height="{h * height:g}" shape-rendering="crispEdges"/>'
            )
        return out

    return TEXT.sub(shapes, svg)
