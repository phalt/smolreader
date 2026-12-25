import asyncio

from textual.app import App

from smolreader.config import THEMES
from smolreader.tui.theme import colors, use_theme


def test_a_theme_changes_the_colours_of_a_running_app():
    async def main() -> None:
        app = App()
        async with app.run_test() as pilot:
            for name, palette in THEMES.items():
                use_theme(app, name)
                await pilot.pause()
                assert app.theme == f"smolreader-{name}"
                assert app.screen.styles.background.hex.lower() == palette.background
                assert colors == palette

    asyncio.run(main())


def test_an_unknown_theme_gives_the_default():
    async def main() -> None:
        app = App()
        async with app.run_test():
            use_theme(app, "rose-pine")
            use_theme(app, "neon")
            assert app.theme == "smolreader-catppuccin-mocha"
            assert colors == THEMES["catppuccin-mocha"]

    asyncio.run(main())
