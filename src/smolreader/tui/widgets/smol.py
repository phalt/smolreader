"""Smol, the mascot, with a book. From smolscribe `tui/widgets/smol.py` at 46ad055."""

from typing import Literal

from rich.style import Style
from rich.text import Text
from textual.color import Color
from textual.widgets import Static

from smolreader.config import MascotConfig
from smolreader.tui.theme import colors
from smolreader.tui.widgets.sprites import Grid, draw

Mood = Literal["reading", "looking_up", "thinking", "done", "sleeping"]
Script = list[tuple[str, int]]

FRAME_S = 0.1
CHEER_S = 3

MOODS: dict[Mood, Script] = {
    "reading": [("read", 35), ("blink", 2), ("read", 25), ("turn1", 2), ("turn2", 2), ("turn3", 2), ("read", 30)],
    "looking_up": [("up", 5), ("up_left", 6), ("up", 3), ("up_right", 6)],
    "thinking": [("think1", 4), ("think2", 4), ("think3", 8), ("think0", 3)],
    "done": [("cheer", 4), ("happy", 4)],
    "sleeping": [("sleep1", 9), ("sleep2", 9)],
}
FACES: dict[Mood, Script] = {
    "reading": [("(˘ᵕ˘)▤", 80), ("(-ᵕ-)▤", 2)],
    "looking_up": [("(˙ᵕ˙)▤", 1)],
    "thinking": [("(˘ᵕ˘).", 4), ("(˘ᵕ˘)‥", 4), ("(˘ᵕ˘)…", 8)],
    "done": [("(^ᵕ^)✧", 1)],
    "sleeping": [("(-ᵕ-)z", 9), ("(-ᵕ-)Z", 9)],
}

MOCHA_COLOURS = {
    "mauve": "#cba6f7",
    "pink": "#f5c2e7",
    "red": "#f38ba8",
    "peach": "#fab387",
    "yellow": "#f9e2af",
    "green": "#a6e3a1",
    "teal": "#94e2d5",
    "blue": "#89b4fa",
    "lavender": "#b4befe",
}
FIXED = {
    "1": MOCHA_COLOURS["red"],
    "2": MOCHA_COLOURS["yellow"],
    "3": MOCHA_COLOURS["green"],
    "4": MOCHA_COLOURS["blue"],
    "5": "#ffffff",
    "7": MOCHA_COLOURS["pink"],
    "8": "#9399b2",
    "G": "#a6adc8",
    "W": "#f5f0ff",
}

INK, WHITE = Color.parse("#11111b"), Color.parse("#ffffff")

look = MascotConfig()


def use_mascot(mascot: MascotConfig) -> None:
    global look
    look = mascot


def _on_background(colour: Color) -> str:
    return (colour if colors.dark else colour.blend(INK, 0.4)).hex


def palette() -> dict[str, str]:
    body = Color.parse(MOCHA_COLOURS[look.colour])
    return FIXED | {
        "O": body.blend(INK, 0.65).hex,
        "B": body.hex,
        "H": body.blend(WHITE, 0.55).hex,
        "S": body.blend(INK, 0.3).hex,
        "E": INK.hex,
        "R": MOCHA_COLOURS["red"],
        "Y": colors.bookmark,
        "L": _on_background(body.blend(WHITE, 0.3)),
    }


def frame_at(script: Script, tick: int) -> str:
    t = tick % sum(ticks for _, ticks in script)
    for name, ticks in script:
        if t < ticks:
            return name
        t -= ticks
    raise AssertionError("the tick is inside the script")


def render(grid: Grid) -> Text:
    pal = palette()
    text = Text()
    for y in range(0, len(grid), 2):
        for top, bottom in zip(grid[y], grid[y + 1], strict=True):
            fg, bg = pal.get(top), pal.get(bottom)
            if fg is None and bg is None:
                text.append(" ")
            elif fg is None:
                text.append("▄", Style(color=bg))
            else:
                text.append("▀", Style(color=fg, bgcolor=bg))
        text.append("\n")
    text.rstrip()
    return text


def bar_face(mood: Mood, tick: int = 0) -> Text:
    text = frame_at(FACES[mood], tick if look.animate else 0)
    return Text(text, Style(color=_on_background(Color.parse(MOCHA_COLOURS[look.colour])), bold=True))


class Face(Static):
    """The face in the bar of an article."""

    DEFAULT_CSS = "Face { width: 8; }"

    def __init__(self) -> None:
        super().__init__()
        self._mood: Mood = "looking_up"
        self._tick = self._cheers = 0
        self._shown = ""

    def on_mount(self) -> None:
        self.set_interval(FRAME_S, self._advance)
        self._advance()

    def set_mood(self, mood: Mood) -> None:
        self._mood, self._tick = mood, 0

    def cheer(self) -> None:
        """Covers the mood for a moment. The mood can change before the end."""
        self._cheers = round(CHEER_S / FRAME_S)

    def _advance(self) -> None:
        face = bar_face("done" if self._cheers else self._mood, self._tick)
        self._tick += 1
        self._cheers = max(0, self._cheers - 1)
        if (key := f"{face.plain}{face.style}") != self._shown:
            self._shown = key
            self.update(face)


class Smol(Static):
    def __init__(self, mood: Mood = "reading") -> None:
        super().__init__()
        self._mood: Mood = mood
        self._tick = 0
        self._shown: tuple[str, MascotConfig, str] | None = None

    def on_mount(self) -> None:
        self.set_interval(FRAME_S, self._advance)
        self._redraw()

    @property
    def mood(self) -> Mood:
        return self._mood

    @mood.setter
    def mood(self, mood: Mood) -> None:
        if mood != self._mood:
            self._mood, self._tick = mood, 0
            if self.is_mounted:
                self._redraw()

    def _advance(self) -> None:
        self._tick += 1
        self._redraw()

    def _redraw(self) -> None:
        name = frame_at(MOODS[self._mood], self._tick if look.animate else 0)
        wanted = (name, look, self.app.theme)
        if wanted == self._shown:
            return
        self._shown = wanted
        grid = draw(look.body, look.size, None if look.item == "none" else look.item, name)
        self.styles.width, self.styles.height = len(grid[0]), len(grid) // 2
        # The width and height styles do the layout when the size changes.
        self.update(render(grid), layout=False)
