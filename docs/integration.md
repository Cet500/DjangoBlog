# Integrating an existing blog

Keep the existing tables, migration labels, URL names, image fields and permissions. Install the integration app for the shared assets. It does not create tables or register models.

```python
INSTALLED_APPS += ["django_blog.integration"]
DJANGO_BLOG = {
    "PRODUCTS": "shop.cards.PRODUCTS",
    "WORDS_PER_MINUTE": 160,
    "IMAGE_SECONDS": 10,
    "PRODUCT_LIMIT": 5,
    "TOPIC_LIMIT": 5,
    "RELATED_LIMIT": 6,
}
```

All keys are optional. A registry can be a dict or a dotted path to a dict. Only allow public objects and trusted template paths. Keep private models, access checks, URL generation, pricing and image handling in the host.

```python
# shop/cards.py
from .models import Book

PRODUCTS = {
    "shop.book": {
        "label": "Book",
        "queryset": lambda: Book.objects.filter(is_public=True),
        "search": ["title"],
        "template": "shop/book_card.html",
        "fields": {"title": "title", "url": "get_absolute_url", "meta": "author.name"},
    }
}
```

The example template receives a single `card` mapping. Use normal Django autoescaping and provide safe URLs from the registry.

```html
<a href="{{ card.url }}"><strong>{{ card.title }}</strong> {{ card.meta }}</a>
```

The renderer does not look up arbitrary Django models. It groups keys by registered type, fetches each type once and preserves the order of placeholders. Missing or unpublished objects disappear. Set up querysets with `select_related` or `prefetch_related` when fields traverse relationships.

## Content outside Django

The base install works without configuring Django. Use the same functions in a writing tool or a validator.

```python
from django_blog.content import prepare, render, validate

body = "<h2>Size</h2><p>[stats][stat 12 cm]Length[/stat][/stats]</p>"
validate(body, models={"shop.book"}, positions={1, 2})
stored, toc = prepare(body)
html = render(stored)
```

`validate` rejects malformed known markers. `prepare` sanitizes and assigns heading IDs. `render` accepts trusted rendering callbacks, including `render_image(position)`, `render_gallery(first, last, index)` and `render_products(keys)`. The last must return one HTML string per key, including empty strings for missing objects. `render_prepared` in the pipeline module is for already-sanitized content only.

| Content | Example | Default rule |
|---|---|---|
| Image | `[image 1]` | Reference an inline image by position |
| Gallery | `[gallery 1 3]` | Inclusive range, same endpoints show one image |
| Article | `[blog 25]` | Up to three published articles, no self links |
| Object | `[product shop.book 7]` | Up to five registered public cards |
| FAQ | `[faq][q]When?[/q][a]Friday.[/a][/faq]` | One or more consecutive question and answer pairs |
| Statistics | `[stats][stat 12 cm]Length[/stat][/stats]` | One to four values per group |
| Icon | `[fa solid check]` | Inline, requires the host's icon styles |

Put each block in its own paragraph. Use the [optional editor app](editor.md) or supply your own assets. Load `django_blog/sceditor_init.js` after SCEditor and call `initArticleEditors({selector: "textarea[name=rich_content]"})`. Native textareas and details elements also work with JavaScript off. `django_blog/article-gallery.js` uses Swiper when supplied by the host.


## Host models and templates

An existing model can inherit from the abstract `django_blog.lifecycle.ArticleLifecycle`
while retaining its own concrete fields. It expects `rich_content`, `toc_json`,
`reading_time`, `created_at`, `updated_at`, `is_published`, `publish_at`,
`published_at` and an `inline_images` reverse manager. Call `super().save()` after
any site-specific preprocessing. Shared querysets are available from
`django_blog.visibility.ArticleQuerySet`. Override `staff_policy` as a static
method to use the site's access rules.

For custom image markup use one renderer object. Only trusted, escaped callbacks
should return HTML. The package sanitizes stored content, rebuilds anchors and
expands all markers in the same order used by its native app.

```python
# journal/presentation.py
from django.template.loader import render_to_string
from django.utils.html import format_html
from django_blog.rendering import HostRenderer
from .models import Entry


def picture(image, *, alt, css_class, loading):
    return format_html(
        '<img src="{}" alt="{}" class="{}" loading="{}">',
        image.image.url, alt, css_class, loading,
    )


renderer = HostRenderer(
    public_articles=Entry.objects.published,
    card=lambda post: render_to_string("journal/card.html", {"article": post}),
    picture=picture,
    gallery_template="journal/gallery.html",
)
```

Set `DJANGO_BLOG["RENDERER"] = "journal.presentation.renderer"` and render
`{{ entry.rich_content_html }}`. Each slide supplies `picture_html` and `caption`.
The gallery receives `slides` and `gallery_index`. Use `prefix` and `slide_key`
to match existing CSS and template variable names.

## Publication and maintenance commands

Use one app mode per settings file. Install `django_blog.integration` with
the existing host app. Install `django_blog` when you want the native models
and migrations. The optional `django_blog.editor` works with either mode.

For an existing article model with an inline image relation, bind the signals
once in settings. Remove equivalent manual signal connections from the host.
Omit `ARTICLE_MODEL` if you only use the assets and standalone functions.

```python
DJANGO_BLOG.update({
    "ARTICLE_MODEL": "journal.Entry",
    "TOPIC_FIELD": "categories",
    "RELATED_FIELD": "related",
    "TIMER": "journal.scheduled.timer",
})

# journal/scheduled.py
from django_blog.publish_timer import PublishTimer
from .models import Entry


def after_publish(pk, deadline, *, request):
    # Invalidate host caches or update a search index here.
    pass


timer = PublishTimer(Entry, after_publish)
```

Set `TOPIC_FIELD` or `RELATED_FIELD` to `None` to skip that relation. The
`inline_images` reverse foreign key supplies images with `position` and
`image` fields. Changes to these images refresh the stored reading time.
`SELF_LINK_ERROR` and `RELATED_LIMIT_ERROR` accept localized messages.
The limit message may contain `%(count)s`.

Run `python manage.py blog_recalculate_reading` to report differences. Add
`--apply` to write the duration column only, in batches of 100. Back up
the target database and check the report before applying any changes.

Process scheduled publications with `python manage.py blog_publish_due` or
`django_blog.middleware.ScheduledPublishMiddleware`. Both use `TIMER`. A
legacy `SCHEDULER` callback accepting `request=` overrides the middleware
only. A saved article invalidates the process-local timer after commit.
Other workers refresh their local state periodically. Use a periodic
command if publication must also work during periods without site traffic.

See [verified imports](import.md) before copying existing data into native
tables. The integration app never creates those tables.
