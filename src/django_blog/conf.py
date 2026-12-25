"""Settings are resolved at call time so tests and per-site overrides work."""

from django.conf import settings
from django.utils.module_loading import import_string


def option(name, default=None):
    return getattr(settings, "DJANGO_BLOG", {}).get(name, default)


def configured(name, default=None):
    """Import a trusted dotted path from settings, never from article text."""
    value = option(name, default)
    return import_string(value) if isinstance(value, str) else value


def product_registry():
    return configured("PRODUCTS", {})


def topic_limit():
    return option("TOPIC_LIMIT", getattr(settings, "BLOG_TOPIC_LIMIT", 5))


def related_limit():
    return option("RELATED_LIMIT", getattr(settings, "BLOG_RELATED_LIMIT", 6))
