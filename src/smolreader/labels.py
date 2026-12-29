"""Short texts that the CLI and the TUI share."""

from datetime import date, datetime

from smolreader.model import Step

STEPS: dict[Step, str] = {"getting": "Getting the page", "reading": "Reading the article"}

NO_ARTICLE = {
    "unreachable": "No reply",
    "blocked": "Blocked",
    "too_big": "Page too big",
    "not_html": "Not a web page",
    "unreadable": "Cannot read the page",
    "too_little_text": "No article text",
}

_NO_SUMMARY = {
    "unreachable": "No reply from {url}",
    "no_model": "No model {model} in Ollama",
    "too_long": "Too long for {model}",
    "bad_reply": "Bad reply from {model}: {detail}",
}


def no_summary(reason: str, detail: str, model: str, url: str) -> str:
    return _NO_SUMMARY[reason].format(detail=detail, model=model, url=url)


def no_models(reason: str, detail: str, url: str) -> str:
    return f"No reply from {url}" if reason == "unreachable" else f"Bad reply from {url}: {detail}"


def age(then: datetime, now: datetime) -> str:
    hours = max(0, int((now - then).total_seconds() // 3600))
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d" if hours < 24 * 365 else f"{hours // (24 * 365)}y"


def day(then: date) -> str:
    return f"{then.day} {then:%b}"
