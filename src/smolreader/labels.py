"""Short texts that the CLI and the TUI share."""

from datetime import date, datetime

NO_ARTICLE = {
    "unreachable": "No reply",
    "blocked": "Blocked",
    "too_big": "Page too big",
    "not_html": "Not a web page",
    "unreadable": "Cannot read the page",
    "too_little_text": "No article text",
}


def age(then: datetime, now: datetime) -> str:
    hours = max(0, int((now - then).total_seconds() // 3600))
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d" if hours < 24 * 365 else f"{hours // (24 * 365)}y"


def day(then: date) -> str:
    return f"{then.day} {then:%b}"
