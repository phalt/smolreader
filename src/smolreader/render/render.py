"""The template environment comes from smolscribe `render/render.py` at 46ad055."""

import json
import re
from collections.abc import Container, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from smolreader.blocks import to_blocks
from smolreader.config.file import ConfigError
from smolreader.highlights import in_order
from smolreader.model import Assist, Highlight
from smolreader.render.article import block_id, one_line, quoted, with_highlights
from smolreader.store.drafts import Draft, Link

if TYPE_CHECKING:
    from jinja2 import Environment

_ISO_DATE = re.compile(r"\d{4}-\d\d-\d\d")


@dataclass(frozen=True)
class HighlightLine:
    quote: str
    note: str
    block_id: str | None

    @classmethod
    def of(cls, highlight: Highlight, blocks: Container[int] = ()) -> HighlightLine:
        found = block_id(highlight.block) if highlight.block in blocks else None
        return cls(highlight.quote, (highlight.note or "").strip(), found)


def render_note(draft: Draft, saved: date, template_dir: Path) -> str:
    article = draft.article
    in_article = {block.number for block in to_blocks(article.markdown)}
    return _render(
        template_dir,
        "article.md.j2",
        title=article.title,
        url=article.url,
        author=article.author,
        published=article.published,
        saved=saved.isoformat(),
        links=draft.links,
        note=draft.note.strip(),
        highlights=[HighlightLine.of(highlight, in_article) for highlight in in_order(draft.highlights)],
        article=with_highlights(article.markdown, draft.highlights),
        **_of_model(draft.assist),
    )


def render_section(added: date, note: str, highlights: Sequence[Highlight], assist: Assist | None = None) -> str:
    return _render(
        None,
        "section.md.j2",
        added=added.isoformat(),
        note=note.strip(),
        highlights=[HighlightLine.of(highlight) for highlight in in_order(highlights)],
        **_of_model(assist),
    )


def _of_model(assist: Assist | None) -> dict[str, object]:
    assist = assist or Assist("", (), "")
    return {"model": assist.model, "summary": assist.summary.strip(), "tags": assist.tags}


def _render(template_dir: Path | None, template: str, **context: object) -> str:
    try:
        return _environment(template_dir).get_template(template).render(context)
    except Exception as error:  # Your template can raise anything.
        if template_dir is None:
            raise
        raise ConfigError(f"Cannot use the template {template}: {' '.join(str(error).split())}") from error


@cache
def _environment(template_dir: Path | None) -> Environment:
    from jinja2 import ChoiceLoader, Environment, FileSystemLoader, PackageLoader, StrictUndefined

    built_in = PackageLoader("smolreader.render")
    environment = Environment(
        loader=built_in if template_dir is None else ChoiceLoader([FileSystemLoader(template_dir), built_in]),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    environment.filters |= {
        "yaml": _yaml,
        "yaml_date": _yaml_date,
        "quote": quoted,
        "one_line": one_line,
        "markdown_link": _markdown_link,
    }
    return environment


def _yaml(value: str) -> str:
    """A JSON string is also a YAML string, so a title with a colon or a quote stays one value."""
    return json.dumps(value, ensure_ascii=False)


def _yaml_date(value: str) -> str:
    return value if _ISO_DATE.fullmatch(value) else _yaml(value)


def _markdown_link(link: Link) -> str:
    url = link.url.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
    return f"[{one_line(link.name)}]({url})"
