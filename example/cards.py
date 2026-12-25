"""Example mapping for a public resource without a separate product table."""

from django_blog.models import Category

REGISTRY = {
    "django_blog.category": {
        "label": "Collection",
        "queryset": lambda: Category.visible_to(None),
        "template": "collection.html",
        "search": ["title"],
        "fields": {"title": "title", "url": "get_absolute_url", "description": "description"},
    },
}
