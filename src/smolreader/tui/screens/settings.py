from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from operator import attrgetter
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Static

from smolreader import labels
from smolreader.api import ConfigError, Reader
from smolreader.assist import AssistFailed, find_model, list_models
from smolreader.config import MASCOT_BODIES, MASCOT_COLOURS, MASCOT_ITEMS, MASCOT_SIZES
from smolreader.config.file import DEFAULT_FOLDER, Config, to_folder, to_vault
from smolreader.paths import with_tilde
from smolreader.tui.paths import PathSuggester
from smolreader.tui.screens.choice import Choice, ChoiceScreen
from smolreader.tui.screens.confirm import ConfirmScreen
from smolreader.tui.screens.line import LineScreen
from smolreader.tui.theme import colors, use_theme
from smolreader.tui.widgets.picker import Picker
from smolreader.tui.widgets.smol import Smol, use_mascot

if TYPE_CHECKING:
    from smolreader.tui.app import ReaderApp

LABEL_WIDTH = 11


@dataclass(frozen=True)
class Field:
    """`name` is where the value is in `Config`."""

    label: str
    name: str
    kind: Literal["line", "theme", "model", "choice", "flag"]
    options: tuple[str, ...] = ()


FIELDS = (
    Field("Vault", "vault", "line"),
    Field("Folder", "folder", "line"),
    Field("Theme", "theme", "theme"),
    Field("Model", "model", "model"),
    None,
    Field("Mascot", "mascot.body", "choice", MASCOT_BODIES),
    Field("Colour", "mascot.colour", "choice", MASCOT_COLOURS),
    Field("Size", "mascot.size", "choice", MASCOT_SIZES),
    Field("Item", "mascot.item", "choice", MASCOT_ITEMS),
    Field("Animation", "mascot.animate", "flag"),
)


def _value(config: Config, field: Field) -> object:
    return attrgetter(field.name)(config)


def _with_value(config: Config, field: Field, value: object) -> Config:
    table, _, name = field.name.rpartition(".")
    if not table:
        return replace(config, **{name: value})
    return replace(config, **{table: replace(getattr(config, table), **{name: value})})


def _to_vault(typed: str) -> Path | None:
    if not typed:
        return None
    vault = to_vault(typed)
    if not vault.is_dir():
        raise ConfigError(f"Not a folder: {typed}")
    return vault


FROM_LINE: dict[str, Callable[[str], object]] = {
    "vault": _to_vault,
    "folder": lambda typed: to_folder(typed or DEFAULT_FOLDER),
    "model": lambda typed: typed or None,
}
"""What a line that you typed means. Raises ConfigError."""


class Rows(Picker[Field]):
    def __init__(self, shown: Callable[[Field], str]) -> None:
        super().__init__(id="rows")
        self._shown = shown

    def draw(self, item: Field, selected: bool, width: int) -> Text:
        accent = Style(color=colors.accent, bold=True)
        text = Text("› " if selected else "  ", accent)
        text.append(f"{item.label:{LABEL_WIDTH}}", accent if selected else Style(color=colors.muted, bold=False))
        return text.append(self._shown(item), Style(color=colors.foreground, bold=selected))


class SettingsScreen(Screen[None]):
    CSS = """
    SettingsScreen #rows { height: auto; margin: 1; }
    SettingsScreen Smol { margin-left: 3; }
    SettingsScreen #keys { dock: bottom; }
    """
    BINDINGS = [Binding("ctrl+s", "save"), Binding("escape", "back")]

    def __init__(self, reader: Reader, config: Config) -> None:
        super().__init__()
        self.reader = reader
        self.saved = self.draft = config
        self.themes, _ = reader.themes()

    @property
    def main(self) -> ReaderApp:
        return cast("ReaderApp", self.app)

    def compose(self) -> ComposeResult:
        yield Static(classes="bar", id="title")
        yield Rows(self._shown)
        yield Smol()
        yield Static(classes="bar", id="keys")

    def on_mount(self) -> None:
        self.query_one(Rows).show(FIELDS, 0)
        self._draw()

    def _shown(self, field: Field) -> str:
        return self._label(field, _value(self.draft, field))

    def _label(self, field: Field, value: object) -> str:
        match value:
            case None:
                return "None"
            case bool():
                return "On" if value else "Off"
            case Path():
                return with_tilde(value)
        if field.kind == "theme" and value in self.themes:
            return self.themes[str(value)].label
        return str(value).replace("_", " ").capitalize() if field.kind == "choice" else str(value)

    def _draw(self) -> None:
        title = Text("smolreader   ", f"bold {colors.accent}").append("Settings", f"not bold {colors.dim}")
        if self.draft != self.saved:
            title.append("   Unsaved", f"not bold {colors.warning}")
        self.query_one("#title", Static).update(title)
        self.query_one("#keys", Static).update(Text("Enter: change  Ctrl+S: save  Esc: back", colors.muted))
        self.query_one(Rows).refresh()

    def _look_like(self, config: Config) -> None:
        use_theme(self.app, config.theme, self.themes)
        use_mascot(config.mascot)
        self.query_one(Smol).redraw()
        self._draw()

    def _set(self, field: Field, value: object) -> None:
        self.draft = _with_value(self.draft, field, value)
        self._look_like(self.draft)

    def on_picker_chosen(self, event: Picker.Chosen) -> None:
        field = self.query_one(Rows).current
        if field is None or self.app.screen is not self:
            return
        match field.kind:
            case "line":
                self._type(field)
            case "theme":
                self._choose_theme(field)
            case "model":
                self._choose_model(field)
            case "choice":
                self._choose(field, [Choice(option, self._label(field, option)) for option in field.options])
            case "flag":
                self._set(field, not _value(self.draft, field))

    def _type(self, field: Field) -> None:
        value = _value(self.draft, field)
        suggester, keys = None, "Enter: set  Esc: cancel"
        if field.kind == "line":
            suggester = PathSuggester(self.draft.vault if field.name == "folder" else None)
            keys = f"Tab: complete  {keys}"
        text = "" if value is None else self._label(field, value)
        read = FROM_LINE[field.name]
        self.app.push_screen(
            LineScreen(field.label, text, lambda typed: self._set(field, read(typed.strip())), keys, suggester)
        )

    def _choose(self, field: Field, choices: Sequence[Choice] = ()) -> ChoiceScreen:
        """You see each choice while you move. With no choices yet, call `show` later."""

        def chosen(choice: Choice | None) -> None:
            if choice:
                self._set(field, choice.value)
            else:
                self._look_like(self.draft)

        screen = ChoiceScreen(field.label, lambda choice: self._look_like(_with_value(self.draft, field, choice.value)))
        self.app.push_screen(screen, chosen)
        if choices:
            screen.show(choices, _value(self.draft, field))
        return screen

    def _choose_theme(self, field: Field) -> None:
        self.themes, errors = self.reader.themes()
        for error in errors.values():
            self.main.say(str(error), error=True)
        self._choose(field, [Choice(name, palette.label) for name, palette in self.themes.items()])

    def _choose_model(self, field: Field) -> None:
        url, model = self.draft.ollama_url, self.draft.model
        screen = self._choose(field)

        def listed(found: tuple[str, ...] | AssistFailed) -> None:
            if not screen.is_current:
                return
            if isinstance(found, AssistFailed):
                screen.dismiss(None)
                self.main.say(labels.no_models(found.reason, found.detail, url), error=True)
                self._type(field)
                return
            same = find_model(model, found) if model else None
            names = found if same or not model else (model, *found)
            choices = [Choice(model if name == same else name, name) for name in names]
            screen.show([Choice(None, "None"), *choices], model)

        self.main.in_background(lambda: list_models(url), listed)

    def action_save(self) -> None:
        try:
            self.reader.write_config(self.saved, self.draft)
        except ConfigError as error:
            self.main.say(str(error), error=True)
            return
        self.saved = self.draft
        self._draw()
        self.main.say("Saved")

    def action_back(self) -> None:
        if self.draft == self.saved:
            self.dismiss()
        else:
            self.app.push_screen(ConfirmScreen("Discard changes?", "discard"), self._discard)

    def _discard(self, yes: bool | None) -> None:
        if yes:
            self._look_like(self.saved)
            self.dismiss()


def open_settings(main: ReaderApp) -> None:
    try:
        config = main.reader.config()
    except ConfigError as error:
        main.say(str(error), error=True)
    else:
        main.push_screen(SettingsScreen(main.reader, config))
