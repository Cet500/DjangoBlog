"""Content pipeline usable without Django, settings or a database."""

from .html_sanitizer import sanitize_rich_html as sanitize
from .reading_time import calculate_reading_time_minutes
from .toc import build_toc_and_anchors
from .validation import Limits, MarkerError, validate

__all__ = [
    "Limits",
    "MarkerError",
    "calculate_reading_time_minutes",
    "prepare",
    "render",
    "sanitize",
    "validate",
]


def prepare(html):
    """Return sanitized HTML with heading IDs and a list of table-of-contents entries."""
    return build_toc_and_anchors(sanitize(html))


def render(html, **kwargs):
    """Render a raw article. Only pass trusted callbacks that return escaped markup."""
    from .pipeline import render_prepared

    body, _ = prepare(html)
    return render_prepared(body, **kwargs)
