"""Common wire values. Host APIs own authentication, scopes and error envelopes."""

import re
from datetime import UTC, datetime

_RFC3339 = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:[.][0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


class TimestampSyntaxError(ValueError):
    """The wire value lacks an explicit, valid UTC offset or seconds."""


def parse_publish_at(value):
    """Interpret a zoned instant. Validate future deadlines only after replay lookup."""
    if value is None:
        return None
    if not isinstance(value, str) or not _RFC3339.fullmatch(value):
        raise TimestampSyntaxError("Expected RFC 3339 with a time zone.")
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except (OverflowError, ValueError) as exc:
        raise ValueError("Invalid publication date.") from exc


def format_utc(moment, *, trim=True):
    if moment.utcoffset() is None:
        raise ValueError("A time zone is required.")
    value = moment.astimezone(UTC).isoformat().removesuffix("+00:00")
    if trim and "." in value:
        value = value.rstrip("0")
    return value + "Z"


def publication_fields(deadline, *, published_at=None):
    """Shared constructor fields for API submissions, including scheduled privacy."""
    return dict(
        is_shown=True,
        is_internal=deadline is not None,
        is_published=deadline is None,
        publish_at=deadline,
        published_at=None if deadline is not None else published_at,
    )


def publication_response(article, deadline, *, url=None, trim=True):
    return {
        "article_id": article.pk,
        "slug": article.slug,
        "url": url or article.get_absolute_url(),
        "status": "scheduled" if deadline is not None else "published",
        "publish_at": format_utc(deadline, trim=trim) if deadline is not None else None,
    }


def page_items(queryset, *, after_id, limit):
    rows = list(queryset.filter(pk__gt=after_id).order_by("pk")[: limit + 1])
    items = rows[:limit]
    return items, items[-1].pk if len(rows) > limit and items else None


class UnknownSlug(ValueError):
    def __init__(self, slug):
        self.slug = slug
        super().__init__("Unknown article reference.")


def resolve_slugs(queryset, slugs):
    """Resolve visible items in one query, retaining request order and DB collation."""
    if not slugs:
        return []
    found = {row.slug: row for row in queryset.filter(slug__in=slugs)}
    result = []
    for slug in slugs:
        row = found.get(slug)
        if row is None:
            # Case or accent equivalence is database-specific.
            row = queryset.filter(slug=slug).first()
        if row is None:
            raise UnknownSlug(slug)
        result.append(row)
    return result
