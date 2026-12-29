import time

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

from smolreader.labels import STEPS
from smolreader.model import Step
from smolreader.tui.theme import colors
from smolreader.tui.widgets import smol
from smolreader.tui.widgets.smol import FRAME_S, Mood, Smol

MOODS: dict[Step, Mood] = {"getting": "looking_up", "reading": "thinking"}
SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class Loading(Vertical):
    DEFAULT_CSS = """
    Loading { padding: 0 3; }
    Loading > Static { height: 1fr; }
    Loading > Smol { margin-bottom: 1; }
    """

    def __init__(self, step: Step) -> None:
        super().__init__()
        self._smol, self._rows = Smol(), Static()
        self._done: list[Step] = []
        self._step = step
        self._since = time.monotonic()
        self._shown = Text()

    def compose(self) -> ComposeResult:
        yield self._smol
        yield self._rows

    def on_mount(self) -> None:
        self.set_interval(FRAME_S, self._draw)
        self._draw()

    def on_resize(self) -> None:
        self.call_after_refresh(self._fit_smol)

    def _fit_smol(self) -> None:
        width, height = self._smol.styles.width, self._smol.styles.height
        if width and height:
            room = self.content_size
            self._smol.display = width.value <= room.width and height.value + 1 + len(STEPS) <= room.height

    def begin(self, step: Step) -> None:
        if step == self._step:
            return
        self._done.append(self._step)
        self._step, self._since = step, time.monotonic()

    def _draw(self) -> None:
        self._smol.mood = MOODS[self._step]
        seconds = time.monotonic() - self._since
        frame = int(seconds / FRAME_S) % len(SPINNER) if smol.look.animate else 0
        text = Text()
        for step in self._done:
            text.append("✓ ", colors.success).append(f"{STEPS[step]}\n", colors.muted)
        text.append(f"{SPINNER[frame]} ", colors.accent).append(STEPS[self._step], colors.foreground)
        text.append(f"  {int(seconds)} s", colors.dim)
        if text != self._shown:
            self._shown = text
            self._rows.update(text, layout=False)
