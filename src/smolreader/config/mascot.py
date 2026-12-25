"""The `[mascot]` table. From smolscribe `config/schema.py` at 46ad055."""

from dataclasses import dataclass

from smolreader.config.fields import Fields

MASCOT_BODIES = ("blob", "cat", "octopus")
MASCOT_SIZES = ("normal", "mini")
MASCOT_ITEMS = (
    "none",
    "sprout",
    "bow",
    "scarf",
    "headphones",
    "sunglasses",
    "party_hat",
    "mushroom_cap",
    "santa_hat",
    "crown",
    "wizard_hat",
)
MASCOT_COLOURS = ("mauve", "pink", "red", "peach", "yellow", "green", "teal", "blue", "lavender")


@dataclass(frozen=True)
class MascotConfig:
    body: str = MASCOT_BODIES[0]
    colour: str = MASCOT_COLOURS[0]
    size: str = MASCOT_SIZES[0]
    item: str = MASCOT_ITEMS[0]
    animate: bool = True


def read_mascot(fields: Fields | None) -> MascotConfig:
    if fields is None:
        return MascotConfig()
    value = MascotConfig(
        body=fields.opt_choice("body", MASCOT_BODIES, MASCOT_BODIES[0]),
        colour=fields.opt_choice("colour", MASCOT_COLOURS, MASCOT_COLOURS[0]),
        size=fields.opt_choice("size", MASCOT_SIZES, MASCOT_SIZES[0]),
        item=fields.opt_choice("item", MASCOT_ITEMS, MASCOT_ITEMS[0]),
        animate=fields.flag("animate", True),
    )
    fields.done()
    return value
