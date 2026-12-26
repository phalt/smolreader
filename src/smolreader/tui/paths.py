"""Completes folder names. From smolscribe `tui/paths.py` at 46ad055."""

import os
from pathlib import Path

from textual.suggester import Suggester


class PathSuggester(Suggester):
    """Completes the last part of a path. The text before that part stays as typed, so `~/Va` gives `~/Vault/`. A path
    that is not a full path starts in `base`.
    """

    def __init__(self, base: Path | None) -> None:
        # No cache, because the folders can change while you type.
        super().__init__(use_cache=False, case_sensitive=True)
        self.base = base

    async def get_suggestion(self, value: str) -> str | None:
        head, slash, part = value.rpartition("/")
        try:
            folder = Path(head + slash).expanduser()
            if not folder.is_absolute():
                if self.base is None:
                    return None
                folder = self.base / folder
            names = sorted((entry.name for entry in os.scandir(folder) if entry.is_dir()), key=str.casefold)
        except OSError, RuntimeError:  # `expanduser` raises RuntimeError for `~nobody`.
            return None
        for name in names:
            if name.casefold().startswith(part.casefold()) and (part.startswith(".") or not name.startswith(".")):
                return f"{head}{slash}{name}/"
        return None
