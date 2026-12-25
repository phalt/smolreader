import asyncio

import pytest
from rich.cells import cell_len
from rich.color import Color
from textual.app import App, ComposeResult

from smolreader.config import MASCOT_BODIES, MASCOT_COLOURS, MASCOT_ITEMS, MASCOT_SIZES, MascotConfig
from smolreader.tui.theme import use_theme
from smolreader.tui.widgets import smol
from smolreader.tui.widgets.items import ITEMS
from smolreader.tui.widgets.smol import FACES, MOCHA_COLOURS, MOODS, Mood, Smol, bar_face, palette, use_mascot
from smolreader.tui.widgets.sprites import Grid, draw

WORN = [None, *MASCOT_ITEMS[1:]]
FRAMES = sorted({name for script in MOODS.values() for name, _ in script})


@pytest.fixture(autouse=True)
def default_smol():
    use_mascot(MascotConfig())
    yield
    use_mascot(MascotConfig())


class Host(App):
    def __init__(self, mood: Mood = "reading") -> None:
        super().__init__()
        self.smol = Smol(mood)

    def compose(self) -> ComposeResult:
        yield self.smol


def on_screen(app: App) -> list[str]:
    region = app.query_one(Smol).region
    lines = [
        app.screen._compositor.render_strips()[y].crop(region.x, region.right) for y in range(region.y, region.bottom)
    ]
    return [f"{segment.text}|{segment.style}" for line in lines for segment in line]


def colours_on_screen(app: App) -> set[str]:
    strips = app.screen._compositor.render_strips()
    found = {c for strip in strips for s in strip if s.style for c in (s.style.color, s.style.bgcolor)}
    return {c.get_truecolor().hex for c in found if isinstance(c, Color)}


@pytest.mark.parametrize("body", MASCOT_BODIES)
@pytest.mark.parametrize(
    ("size", "item", "cells"),
    [("normal", None, (16, 8)), *[("normal", item, (16, 9)) for item in WORN[1:]], ("mini", None, (10, 5))],
)
def test_every_frame_fills_one_box_with_known_colours(body: str, size: str, item: str | None, cells: tuple[int, int]):
    for name in FRAMES:
        grid = draw(body, size, item, name)
        assert (len(grid) / 2, {len(row) for row in grid}) == (cells[1], {cells[0]}), name
        assert set("".join(grid)) <= {".", *palette()}, name


def _shows(grid: Grid, art: Grid) -> bool:
    height, width = len(grid) - len(art) + 1, len(grid[0]) - len(art[0]) + 1
    return any(
        all(ch in (".", grid[y + dy][x + dx]) for dy, line in enumerate(art) for dx, ch in enumerate(line))
        for y in range(height)
        for x in range(width)
    )


@pytest.mark.parametrize("body", MASCOT_BODIES)
@pytest.mark.parametrize("item", ITEMS)
def test_an_item_shows_in_full_in_every_mood(body: str, item: str):
    for name in FRAMES:
        assert _shows(draw(body, "normal", item, name), ITEMS[item].art), name


def test_sunglasses_do_not_move_when_smol_blinks():
    assert draw("blob", "normal", "sunglasses", "blink") == draw("blob", "normal", "sunglasses", "read")


@pytest.mark.parametrize("name", ["sleep1", "sleep2"])
@pytest.mark.parametrize("body", MASCOT_BODIES)
def test_a_sleeping_smol_shows_its_eyes_and_mouth_above_the_book(body: str, name: str):
    grid = draw(body, "normal", None, name)
    ink = [y for y, row in enumerate(grid) if "E" in row]
    assert len(ink) == 2 and ink[1] < min(y for y, row in enumerate(grid) if "W" in row)


def test_a_mini_smol_wears_nothing():
    assert draw("cat", "mini", "crown", "read") == draw("cat", "mini", None, "read")


def test_every_item_and_colour_in_the_settings_exists():
    assert [*ITEMS] == WORN[1:]
    assert [*MOCHA_COLOURS] == [*MASCOT_COLOURS]


@pytest.mark.parametrize("item", WORN)
@pytest.mark.parametrize("size", MASCOT_SIZES)
@pytest.mark.parametrize("body", MASCOT_BODIES)
def test_every_mood_moves_and_looks_different(body: str, size: str, item: str | None):
    shown = {mood: {tuple(draw(body, size, item, name)) for name, _ in script} for mood, script in MOODS.items()}
    assert all(len(frames) > 1 for frames in shown.values())
    first = [tuple(draw(body, size, item, script[0][0])) for script in MOODS.values()]
    assert len(set(first)) == len(MOODS)


def test_the_bar_face_keeps_its_width():
    shown = {bar_face(mood, tick).plain for mood in FACES for tick in range(200)}
    assert {cell_len(text) for text in shown} == {6}


def test_the_reading_face_is_calm():
    shown = [bar_face("reading", tick).plain for tick in range(600)]
    assert shown[0] == "(˘ᵕ˘)▤"
    assert shown.count("(˘ᵕ˘)▤") > 0.95 * len(shown)
    assert sum(a != b for a, b in zip(shown, shown[1:], strict=False)) <= 16


def test_smol_draws_its_mood_and_changes_with_it(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(smol, "FRAME_S", 3600.0)

    async def main() -> None:
        app = Host()
        async with app.run_test(size=(40, 12)) as pilot:
            use_theme(app, "catppuccin-mocha")
            seen = {}
            for mood in MOODS:
                app.smol.mood = mood
                await pilot.pause()
                seen[mood] = on_screen(app)
                assert app.smol.region.size == (16, 8)
            assert len({tuple(lines) for lines in seen.values()}) == len(MOODS)
            app.smol.mood = "reading"
            await pilot.pause()
            assert on_screen(app) == seen["reading"]
            assert {"#cba6f7", "#f5f0ff", "#89b4fa", "#9399b2"} <= colours_on_screen(app)

    asyncio.run(main())


@pytest.mark.parametrize("animate", [True, False])
def test_only_an_animated_smol_moves(monkeypatch: pytest.MonkeyPatch, animate: bool):
    monkeypatch.setattr(smol, "FRAME_S", 0.001)
    use_mascot(MascotConfig(animate=animate))

    async def main() -> None:
        app = Host("sleeping")
        async with app.run_test(size=(40, 12)) as pilot:
            seen = set()
            for _ in range(500 if animate else 30):
                await pilot.pause(0.005)
                seen.add(tuple(on_screen(app)))
                if len(seen) == 2:
                    break
            assert len(seen) == (2 if animate else 1)

    asyncio.run(main())
    assert len({bar_face("sleeping", tick).plain for tick in range(30)}) == (2 if animate else 1)


def test_a_change_of_settings_or_theme_shows_at_once(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(smol, "FRAME_S", 0.01)

    async def main() -> None:
        app = Host("sleeping")
        async with app.run_test(size=(40, 12)) as pilot:
            use_theme(app, "catppuccin-mocha")
            use_mascot(MascotConfig(body="cat", item="crown", animate=False))
            await pilot.pause(0.1)
            assert app.smol.region.size == (16, 9)
            dark = colours_on_screen(app)
            use_theme(app, "catppuccin-latte")
            await pilot.pause(0.1)
            assert palette()["L"] in {c.upper() for c in colours_on_screen(app)} - {c.upper() for c in dark}

    asyncio.run(main())


def test_smol_draws_only_when_the_frame_changes(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(smol, "FRAME_S", 3600.0)
    drawn = []
    monkeypatch.setattr(smol, "render", lambda grid: drawn.append(grid) or "")

    async def main() -> None:
        app = Host()
        async with app.run_test():
            drawn.clear()
            for _ in range(sum(ticks for _, ticks in MOODS["reading"])):
                app.smol._advance()
            assert len(drawn) == len(MOODS["reading"]) - 1

    asyncio.run(main())


def test_a_mood_set_before_the_app_starts_shows():
    async def main() -> None:
        app, asleep = Host(), Host("sleeping")
        app.smol.mood = "sleeping"
        async with app.run_test(size=(40, 12)), asleep.run_test(size=(40, 12)):
            assert on_screen(app) == on_screen(asleep)

    use_mascot(MascotConfig(animate=False))
    asyncio.run(main())
