"""Report invalid configuration before processing a request."""

from django.core.checks import Error, Tags, register

from .conf import option, product_registry


@register(Tags.models)
def check_blog(app_configs, **kwargs):
    errors = []
    for key, default, minimum in (
        ("TOPIC_LIMIT", 5, 0),
        ("RELATED_LIMIT", 6, 0),
        ("PRODUCT_LIMIT", 5, 0),
        ("ARTICLE_LIMIT", 3, 0),
        ("WORDS_PER_MINUTE", 160, 1),
        ("IMAGE_SECONDS", 10, 0),
        ("PAGE_SIZE", 10, 1),
        ("FEED_LIMIT", 20, 1),
    ):
        value = option(key, default)
        if type(value) is not int or value < minimum:
            errors.append(
                Error(f"DJANGO_BLOG[{key!r}] requires an integer >= {minimum}.", id="django_blog.E001")
            )
    try:
        products = product_registry()
    except (ImportError, AttributeError) as exc:
        return errors + [Error(f"Unable to import PRODUCTS: {exc}", id="django_blog.E002")]
    if not isinstance(products, dict):
        return errors + [Error("PRODUCTS must be a mapping.", id="django_blog.E002")]
    for model, spec in products.items():
        if (
            not isinstance(spec, dict)
            or not callable(spec.get("queryset"))
            or not spec.get("label")
            or not spec.get("template")
            or not {"title", "url"} <= set(spec.get("fields", {}))
        ):
            errors.append(Error(f"Invalid public product mapping for {model!r}.", id="django_blog.E003"))
    return errors
