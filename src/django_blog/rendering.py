"""Rendering callbacks shared by the default UI and custom hosts."""

from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from .conf import option
from .content import prepare
from .content.blog_embed import collect_blog_embed_ids
from .content.pipeline import protect_attributes, render_prepared
from .product_embed import render_cards


def render_body(article, public_articles, *, render_card, render_image, render_gallery, prefix="blog"):
    """Read only public card targets. Never interpret markers in callback output."""
    limit = option("ARTICLE_LIMIT", 3)
    # Legacy fixtures and bulk imports can bypass model.save().
    content, _ = prepare(article.rich_content)
    ids = collect_blog_embed_ids(protect_attributes(content), source_pk=article.pk, max_embeds=limit)
    cards = public_articles.filter(pk__in=ids).exclude(slug="").in_bulk() if ids else {}

    def fragment(callback):
        def escaped(*args):
            return str(callback(*args) or "").replace("[", "&#91;")

        return escaped

    return mark_safe(
        render_prepared(
            content,
            source_pk=article.pk,
            articles=cards,
            max_articles=limit,
            render_card=fragment(render_card),
            render_image=fragment(render_image),
            render_gallery=fragment(render_gallery),
            render_products=render_cards,
            prefix=prefix,
        )
    )


def default_body(article, public_articles):
    images = {image.position: image for image in article.inline_images.all() if image.image}

    def render(template, **context):
        return render_to_string("django_blog/" + template + ".html", context).strip()

    def gallery(start, end, index):
        slides = [image for pos, image in images.items() if start <= pos <= end]
        return render("gallery", slides=slides, index=index) if len(slides) >= 2 else ""

    return render_body(
        article,
        public_articles,
        render_card=lambda item: render("card", article=item),
        render_image=lambda pos: render("image", image=images[pos]) if pos in images else "",
        render_gallery=gallery,
    )
