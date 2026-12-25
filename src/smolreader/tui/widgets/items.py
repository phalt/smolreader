"""The items that Smol can wear. From smolscribe `tui/widgets/items.py` at 46ad055."""

from typing import Literal, NamedTuple


class Item(NamedTuple):
    """`y` counts from the anchor row of the body, and `x` from the left side of the body."""

    anchor: Literal["head", "eyes", "neck"]
    y: int
    x: int
    art: list[str]


ITEMS: dict[str, Item] = {
    "sprout": Item("head", -3, 4, ["33..33", "333333", "..33.."]),
    "bow": Item("head", -1, 8, ["77..77", "777777", "77..77"]),
    "scarf": Item("neck", 0, 0, ["11155111551111", ".111551115511.", "........1155..", "........1155.."]),
    "headphones": Item(
        "head",
        -1,
        -1,
        [
            ".....888888.....",
            "...88......88...",
            "..8..........8..",
            ".8............8.",
            "44............44",
            "44............44",
            "44............44",
        ],
    ),
    "sunglasses": Item("eyes", 0, 1, ["EEEEEEEEEEEE", ".E5EE..E5EE.", "..EE....EE.."]),
    "party_hat": Item("head", -4, 4, ["..22..", "..77..", ".4444.", ".7777.", "444444"]),
    "mushroom_cap": Item(
        "head", -3, 0, ["....111111....", "..1155111111..", ".111551111551.", "11111111111551", "11551111111111"]
    ),
    "santa_hat": Item("head", -4, 1, [".....111....", "...1111111..", "..11111111.5", ".1111111111.", "555555555555"]),
    "crown": Item("head", -3, 3, ["2..22..2", "22.22.22", "22122122", "22222222"]),
    "wizard_hat": Item(
        "head",
        -5,
        0,
        [
            ".......44.....",
            "......4444....",
            ".....442444...",
            "....44444244..",
            "...4424444444.",
            "44444444444444",
        ],
    ),
}
