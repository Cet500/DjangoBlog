"""Render sanitized HTML. Site callbacks own the HTML they return."""

from __future__ import annotations

import re

from .blog_embed import replace_blog_embed_markers
from .fa_markers import replace_fa_icon_markers
from .faq_markers import replace_faq_markers
from .gallery_markers import replace_gallery_markers
from .image_markers import replace_image_markers
from .marker_html import splice_block_replacement
from .product_markers import references
from .stats_markers import replace_stats_markers

_TAG = re.compile(r"""<(?:[^<>"']|"[^"]*"|'[^']*')*>""")


def protect_attributes(html):
    # A marker in e.g. a link title must never create tags in an attribute.
    return _TAG.sub(lambda m: m[0].replace("[", "&#91;"), html)


def replace_objects(html, render_cards):
    refs = list(references(html))
    if not refs:
        return html
    keys = [(ref.model, ref.pk) for ref in refs]
    cards = list(render_cards(keys)) if render_cards else [""] * len(keys)
    for ref, card in reversed(list(zip(refs, cards, strict=True))):
        html = splice_block_replacement(html, ref.start, ref.end, card)
    return html


def _empty(*args):
    return ""


def render_prepared(
    html,
    *,
    source_pk=None,
    articles=None,
    render_card=_empty,
    render_image=_empty,
    render_gallery=_empty,
    render_products=None,
    prefix="blog",
    max_articles=3,
):
    """Render HTML returned by prepare(). Callbacks may use preloaded data."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", prefix):
        raise ValueError("Invalid CSS prefix")
    html = protect_attributes(html)
    html = replace_gallery_markers(html, render_image=render_image, render_gallery=render_gallery)
    html = replace_image_markers(html, render_image=render_image)
    html = replace_blog_embed_markers(
        html,
        source_pk=source_pk,
        articles_by_id=articles or {},
        render_card=render_card,
        max_embeds=max_articles,
    )
    html = replace_faq_markers(html, css_class=f"{prefix}-faq")
    html = replace_stats_markers(html, css_class=f"{prefix}-stats")
    return replace_objects(replace_fa_icon_markers(html), render_products)
