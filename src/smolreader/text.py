"""Makes remote text safe to print in a terminal. Every title, article and model reply goes through here."""

import re

_ESCAPES = re.compile(
    r"(?:\x1b\]|\x9d)[^\x07\x1b\x9c\x9d]*(?:\x07|\x1b\\|\x9c)"  # OSC, for example a title change or a link
    r"|(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]"  # CSI, for example a colour or a cursor move
    r"|\x1b.",
    re.DOTALL,
)
_CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
"""All control characters except tab and newline, and the marks that change the text direction."""


def clean_text(text: str) -> str:
    """Keeps the lines and tabs."""
    text = _ESCAPES.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    return _CONTROLS.sub("", text)


def clean_line(text: str) -> str:
    return " ".join(clean_text(text).split())
