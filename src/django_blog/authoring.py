"""Shared strict validation for editors and API writers."""

from django.core.exceptions import ValidationError

from .conf import option, product_registry
from .content import Limits, MarkerError, prepare, validate


def validate_body(value, *, positions=None):
    try:
        validate(
            prepare(value or "")[0],
            models=product_registry().keys(),
            positions=positions,
            limits=Limits(articles=option("ARTICLE_LIMIT", 3), products=option("PRODUCT_LIMIT", 5)),
        )
    except MarkerError as exc:
        raise ValidationError(str(exc)) from exc
