"""Report invalid configuration before processing a request."""

from django.apps import apps
from django.core.checks import Error, Tags, register

from .conf import configured, option, product_registry, related_limit, topic_limit
from .content.product_markers import parse_key


@register(Tags.models)
def check_blog(app_configs, **kwargs):
    errors = []
    native = apps.is_installed("django_blog")
    if native and apps.is_installed("django_blog.integration"):
        errors.append(
            Error("Install only one of django_blog or django_blog.integration.", id="django_blog.E004")
        )
    hooks = ["FETCH_HITS", "RENDERER", "SCHEDULER", "API_AUTHENTICATE"]
    if not native:
        hooks.append("TIMER")
    for name in hooks:
        try:
            hook = configured(name)
        except (ImportError, AttributeError, ValueError):
            errors.append(Error(f"Cannot import DJANGO_BLOG[{name!r}].", id="django_blog.E005"))
            continue
        if hook is None:
            continue
        if name == "TIMER":
            valid = all(
                callable(getattr(hook, method, None))
                for method in ("publish_due", "maybe_publish_due", "reset")
            )
        else:
            valid = callable(hook)
        if not valid:
            errors.append(Error(f"Invalid DJANGO_BLOG[{name!r}] hook.", id="django_blog.E005"))
    for key, default, minimum in (
        ("TOPIC_LIMIT", topic_limit(), 0),
        ("RELATED_LIMIT", related_limit(), 0),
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
    except (ImportError, AttributeError, ValueError) as exc:
        return errors + [Error(f"Unable to import PRODUCTS: {exc}", id="django_blog.E002")]
    if not isinstance(products, dict):
        return errors + [Error("PRODUCTS must be a mapping.", id="django_blog.E002")]
    for model, spec in products.items():
        if (
            not isinstance(model, str)
            or not model
            or parse_key(f"{model} 1")[0] != model
            or not isinstance(spec, dict)
            or not isinstance(spec.get("fields"), dict)
            or not callable(spec.get("queryset"))
            or not spec.get("label")
            or not spec.get("template")
            or not {"title", "url"} <= set(spec.get("fields", {}))
        ):
            errors.append(Error(f"Invalid public product mapping for {model!r}.", id="django_blog.E003"))
    return errors
