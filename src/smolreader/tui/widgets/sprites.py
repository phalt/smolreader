"""The pixels of Smol and the book, and the poses.

The bodies are from smolscribe `tui/widgets/sprites.py` at 46ad055.
"""

from functools import cache
from typing import Literal, NamedTuple

from smolreader.tui.widgets.items import ITEMS

Grid = list[str]

# Each letter is a palette key, see `palette` in smol.py. "." is empty.
# O outline, B body, H highlight, S shade, E eyes and mouth, R blush,
# W page, G text on a page, Y sparkle, L marks (dots, zzz).
# A digit is a fixed colour. 4 is the cover of the book, and 8 is its spine.
BODIES: dict[str, Grid] = {
    "blob": [
        "....OOOOOO....",
        "..OOHHBBBBOO..",
        ".OHHBBBBBBBBO.",
        ".OHBBBBBBBBBO.",
        "OBBBEBBBBEBBBO",
        "OBBBEBBBBEBBBO",
        "OBRRBBEEBBRRBO",
        "OBBBBBBBBBBBBO",
        "OSBBBBBBBBBBSO",
        ".OSSBBBBBBSSO.",
        "..OOOOOOOOOO..",
        "...OO....OO...",
    ],
    "cat": [
        ".OO........OO.",
        "OHBO......OBBO",
        "OHBBOOOOOOBBBO",
        "OBBBHHBBBBBBBO",
        "OBBBBBBBBBBBBO",
        "OBBBEBBBBEBBBO",
        "OBBBEBBBBEBBBO",
        "OBRRBBEEBBRRBO",
        "OSBBBBBBBBBBSO",
        ".OSSSBBBBSSSO.",
        "..OOOOOOOOOO..",
        "..............",
    ],
    "octopus": [
        ".....OOOO.....",
        "...OOHHBBOO...",
        "..OHHBBBBBBO..",
        ".OHBBBBBBBBBO.",
        ".OBBEBBBBEBBO.",
        "OBBBEBBBBEBBBO",
        "OBRRBBEEBBRRBO",
        "OBBBBBBBBBBBBO",
        "OSBBBBBBBBBBSO",
        "OSBSBSBBSBSBSO",
        "OSOSOSOOSOSOSO",
        ".O.O.O..O.O.O.",
    ],
}
MINI_BODIES: dict[str, Grid] = {
    "blob": ["..OOOO..", ".OHBBBO.", "OBEBBEBO", "ORBEEBRO", ".OSSSSO.", "..O..O.."],
    "cat": [".O....O.", "OHO..OBO", "OBBOOBBO", "OBEBBEBO", "ORBEEBRO", ".OSSSSO."],
    "octopus": ["..OOOO..", ".OHBBBO.", "OBEBBEBO", "ORBEEBRO", "OSBSSBSO", "O.O..O.O"],
}

BOOKS: dict[str, Grid] = {
    "open": [
        "..WWWWW88WWWWW..",
        "..WGGWW88WWGGW..",
        "..WWWWW88WWWWW..",
        "..444444444444..",
    ],
    "turn1": [
        "...........WWW..",
        ".........WWWWW..",
        "..WWWWW8WWGGWW..",
        "..WGGWW8WWWW88..",
        "..WWWWW888WWWW..",
        "..444444444444..",
    ],
    "turn2": [
        ".......8W.......",
        ".......8W.......",
        ".......8W.......",
        "..WWWWW8WWWWWW..",
        "..WGGWW8WWWGGW..",
        "..WWWWW8WWWWWW..",
        "..444444444444..",
    ],
    "turn3": [
        "..WWW...........",
        "..WWWWW.........",
        "..WWGGWW8WWWWW..",
        "..88WWWW8WWGGW..",
        "..WWWW888WWWWW..",
        "..444444444444..",
    ],
    "tent": [
        "....44488444....",
        "..444448844444..",
        ".44444488444444.",
        "4WWWWW....WWWWW4",
        "WW............WW",
    ],
}
MARKS: dict[str, Grid] = {
    "dots1": ["....LL..........", "....LL.........."],
    "dots2": ["....LL.LL.......", "....LL.LL......."],
    "dots3": ["....LL.LL.LL....", "....LL.LL.LL...."],
    "zz1": ["..........LLLL..", "............L...", "...........L....", "..........LLLL.."],
    "zz2": ["............LLLL", "..............L.", ".............L..", "............LLLL"],
    "sparkle1": [".Y..............", "YLY...........Y.", ".Y.............."],
    "sparkle2": ["..............Y.", ".Y...........YLY", "..............Y."],
}
MINI_BOOKS: dict[str, Grid] = {
    "open": [".WWW88WWW.", ".WGW88WGW.", ".44444444."],
    "turn1": ["........W.", ".WWW88WW8.", ".WGW88WG8.", ".44444444."],
    "turn2": ["....8W....", "....8W....", ".WWW8WWWW.", ".WGW8WWGW.", ".44444444."],
    "turn3": [".W........", ".8WW88WWW.", ".8GW88WGW.", ".44444444."],
    "tent": ["...4884...", ".44488444.", "WWW....WWW"],
}
MINI_MARKS: dict[str, Grid] = {
    "dots1": ["", "...L......"],
    "dots2": ["", "...L.L...."],
    "dots3": ["", "...L.L.L.."],
    "zz1": ["", "........L."],
    "zz2": [".......LL.", "........L.", "........LL"],
    "sparkle1": ["Y.........", "........Y."],
    "sparkle2": [".........Y", ".Y........"],
}


class Kit(NamedTuple):
    bodies: dict[str, Grid]
    height: int
    chin: int
    """The rows of the body that show between the mouth and the book."""
    books: dict[str, Grid]
    marks: dict[str, Grid]


KITS = {
    "normal": Kit(BODIES, 16, 1, BOOKS, MARKS),
    "mini": Kit(MINI_BODIES, 10, 0, MINI_BOOKS, MINI_MARKS),
}


class Pose(NamedTuple):
    book: str = "open"
    eyes: Literal["open", "closed", "happy", "up"] = "open"
    look: int = 0
    lift: int = 0
    book_lift: int = 0
    marks: str = ""


POSES = {
    "read": Pose(),
    "blink": Pose(eyes="closed"),
    "turn1": Pose("turn1"),
    "turn2": Pose("turn2"),
    "turn3": Pose("turn3"),
    "up": Pose(eyes="up", lift=1),
    "up_left": Pose(eyes="up", look=-1, lift=1),
    "up_right": Pose(eyes="up", look=1, lift=1),
    "think0": Pose(eyes="up"),
    "think1": Pose(eyes="up", marks="dots1"),
    "think2": Pose(eyes="up", marks="dots2"),
    "think3": Pose(eyes="up", marks="dots3"),
    "happy": Pose(eyes="happy", marks="sparkle1"),
    "cheer": Pose(eyes="happy", lift=1, book_lift=1, marks="sparkle2"),
    "sleep1": Pose("tent", "closed", marks="zz1"),
    "sleep2": Pose("tent", "closed", marks="zz2"),
}


def paste(base: Grid, top: Grid, y: int, x: int = 0) -> Grid:
    rows = [list(row) for row in base]
    for dy, line in enumerate(top):
        for dx, ch in enumerate(line):
            if ch != "." and 0 <= y + dy < len(rows) and 0 <= x + dx < len(rows[0]):
                rows[y + dy][x + dx] = ch
    return ["".join(row) for row in rows]


def _with_eyes(body: Grid, pose: Pose) -> Grid:
    rows = [i for i, row in enumerate(body) if "E" in row and "EE" not in row]
    cols = [i for i, ch in enumerate(body[rows[0]]) if ch == "E"]
    mini, ink = len(rows) == 1, "E"
    if pose.eyes == "open":
        return body
    if pose.eyes == "closed":
        # A mini eye is one pixel, so a closed one turns to shade.
        points, ink = [(rows[-1], c) for c in cols], "S" if mini else "E"
    elif pose.eyes == "happy" and not mini:
        points = [(rows[0], c) for c in cols] + [(rows[0] + 1, c + d) for c in cols for d in (-1, 1)]
    else:
        points = [(row - 1, c + pose.look) for row in rows for c in cols]
    out = [row.replace("E", "B") if i in rows else row for i, row in enumerate(body)]
    for y, x in points:
        out = paste(out, [ink], y, x)
    return out


def _mouth(body: Grid) -> int:
    return next(i for i, row in enumerate(body) if "EE" in row)


@cache
def draw(body: str, size: str, item: str | None, pose_name: str) -> Grid:
    """One frame. The box depends only on `size` and on whether Smol wears an item. A mini body wears nothing."""
    kit, pose = KITS[size], POSES[pose_name]
    normal, asleep = size == "normal", pose.book == "tent"
    worn = ITEMS[item] if item and normal else None
    scarf = worn is not None and worn.anchor == "neck"
    ears = 2 if body == "cat" and normal else 0
    height = kit.height + (2 if worn else 0)
    book = kit.books[pose.book]

    pixels = _with_eyes(kit.bodies[body], pose)
    if asleep and normal:
        # Without its chin and an empty eye row, the body leaves room for a book on top of a hat.
        gone = (_mouth(pixels) - 2, _mouth(pixels) + 1)
        pixels = [row for i, row in enumerate(pixels) if i not in gone and row.strip(".")]
    mouth = _mouth(pixels)
    neck = mouth + (1 if asleep else 2)

    if asleep:
        top = height - max(len(pixels), neck + len(worn.art) if worn and scarf else 0)
        book_top = top - (3 if ears else 2)
        if worn and worn.anchor == "head":
            book_top = min(book_top, top + ears + worn.y - 3)
    else:
        # A scarf shows between the mouth and the book.
        top = height - len(kit.books["open"]) - (mouth + 1 + kit.chin) - (2 if scarf else 0) - pose.lift
        book_top = height - len(book) - pose.book_lift

    grid = paste(["." * (len(pixels[0]) + 2)] * height, pixels, top, 1)
    grid = paste(grid, book, book_top)
    if pose.marks:
        grid = paste(grid, kit.marks[pose.marks], 0)
    if worn:
        up = pose.eyes == "up" and worn.anchor == "eyes"
        row = {"head": ears, "eyes": mouth - 2, "neck": neck}[worn.anchor] - (1 if up else 0)
        grid = paste(grid, worn.art, top + row + worn.y, 1 + worn.x + (pose.look if up else 0))
    return grid
