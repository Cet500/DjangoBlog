"""Shared rendering order after the site resolves images and galleries."""

from .content.fa_markers import replace_fa_icon_markers
from .content.faq_markers import replace_faq_markers
from .content.pipeline import protect_attributes
from .content.stats_markers import replace_stats_markers


def render_article(html, *, source_pk, embed, prefix):
    html = embed(protect_attributes(html), source_pk=source_pk)
    html = replace_faq_markers(html, css_class=f"{prefix}-faq")
    html = replace_stats_markers(html, css_class=f"{prefix}-stats")
    from .product_embed import replace_products

    return replace_products(replace_fa_icon_markers(html))
