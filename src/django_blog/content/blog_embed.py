"""Render [blog N] markers as article cards.

Contract:
- N is the article id;
- at most 3 embeds; later markers are removed;
- a missing, unpublished, internal, hidden or self target is removed;
- the site loads public articles and renders its own card.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from .identifiers import marker_number
from .marker_html import splice_block_replacement

BLOG_MARKER_RE = re.compile(r"\[\s*blog\s+(\d+)\s*\]", re.IGNORECASE)
MAX_BLOG_EMBEDS = 3
BLOG_EMBED_EXCERPT_MAX = 200


def collect_blog_embed_ids(
    html: str,
    *,
    source_pk: int | None,
    max_embeds: int = MAX_BLOG_EMBEDS,
) -> list[int]:
    ids: list[int] = []
    seen: set[int] = set()
    for match in BLOG_MARKER_RE.finditer(html or ""):
        pk = marker_number(match.group(1))
        if not pk or pk in seen or max_embeds <= 0:
            continue
        if source_pk is not None and pk == source_pk:
            continue
        seen.add(pk)
        ids.append(pk)
        if len(ids) >= max_embeds:
            break
    return ids


def replace_blog_embed_markers(
    html: str,
    *,
    source_pk: int | None,
    articles_by_id: Mapping[int, object],
    render_card: Callable[[object], str],
    max_embeds: int = MAX_BLOG_EMBEDS,
) -> str:
    if not html:
        return ""
    matches = list(BLOG_MARKER_RE.finditer(html))
    if not matches:
        return html

    result = html
    for index, match in reversed(list(enumerate(matches))):
        start, end = match.start(), match.end()
        pk = marker_number(match.group(1))
        if not pk or index >= max_embeds:
            replacement = ""
        else:
            article = articles_by_id.get(pk)
            if article is None or (source_pk is not None and pk == source_pk):
                replacement = ""
            else:
                replacement = render_card(article)
        result = splice_block_replacement(result, start, end, replacement)
    return result
