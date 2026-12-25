"""Rendering callbacks shared by the default UI and custom hosts."""

from collections.abc import Callable
from dataclasses import dataclass
from html import escape

from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from .conf import option
from .content import build_toc_and_anchors, sanitize
from .content.blog_embed import BLOG_EMBED_EXCERPT_MAX, collect_blog_embed_ids
from .content.gallery_markers import MIN_GALLERY_SLIDES
from .content.pipeline import protect_attributes, render_prepared
from .product_embed import render_cards


def render_body(article, public_articles, *, render_card, render_image, render_gallery, prefix="blog"):
    """Read only public card targets. Never interpret markers in callback output."""
    limit = option("ARTICLE_LIMIT", 3)
    # Legacy fixtures and bulk imports can bypass model.save().
    content, _ = build_toc_and_anchors(sanitize(article.rich_content), preserve_spacing=True)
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


def excerpt(text, limit=BLOG_EMBED_EXCERPT_MAX):
    value = " ".join((text or "").split())
    if len(value) <= limit:
        return value
    cut = value[: limit + 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut[:limit].rstrip(".,;:") + "…"


@dataclass(frozen=True)
class HostRenderer:
    """Let hosts choose URLs, accessible markup and image services.

    The picture callback returns trusted markup for a single image. It receives
    the image instance, alt, css_class and loading keyword arguments.
    """

    public_articles: Callable
    card: Callable
    picture: Callable
    gallery_template: str
    prefix: str = "blog"
    slide_key: str = "picture_html"

    def __call__(self, article):
        images = {item.position: item for item in article.inline_images.all() if item.image}

        def render(row, role, loading):
            return self.picture(
                row,
                alt=row.alt_text or article.title,
                css_class=f"{self.prefix}-inline-{role}__img",
                loading=loading,
            )

        def render_image(position):
            row = images.get(position)
            if row is None:
                return ""
            picture = render(row, "image", "lazy")
            if not picture:
                return ""
            css = self.prefix + "-inline-image"
            caption = ""
            if row.caption:
                caption = f'<figcaption class="{css}__caption">{escape(row.caption)}</figcaption>'
            return f'<figure class="{css}">{picture}{caption}</figure>'

        def render_gallery(start, end, index):
            # The cost depends on available rows, never on a user-supplied range.
            slides = []
            for pos, row in sorted(images.items()):
                if start <= pos <= end:
                    picture = render(row, "gallery", "lazy" if slides else "eager")
                    if picture:
                        slides.append({self.slide_key: picture, "caption": (row.caption or "").strip()})
            if len(slides) < MIN_GALLERY_SLIDES:
                return ""
            return render_to_string(self.gallery_template, {"slides": slides, "gallery_index": index})

        return render_body(
            article,
            self.public_articles(),
            render_card=self.card,
            render_image=render_image,
            render_gallery=render_gallery,
            prefix=self.prefix,
        )
