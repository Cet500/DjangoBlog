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

Put each block in its own paragraph. Provide paths to the optional editor and its themes yourself. The package ships the initialization adapter, not the editor or its assets. Load `django_blog/sceditor_init.js` after SCEditor and call `initArticleEditors({selector: "textarea[name=rich_content]"})`. Native textareas and details elements also work with JavaScript off. `django_blog/article-gallery.js` uses Swiper when supplied by the host.
