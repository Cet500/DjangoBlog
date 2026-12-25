"""Reading time of article text and visible media, rounded once."""

from __future__ import annotations

import math
import re
from html import unescape

from .fa_markers import FA_ICON_MARKER_RE

DEFAULT_READING_SPEED_WPM = 160
IMAGE_SECONDS = 10

_EMBEDDED = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
_TOKEN = re.compile(
    r"""<(?:[^<>"']|"[^"]*"|'[^']*')*>|\[\s*(?:image|gallery)\s+[0-9]+(?:\s+[0-9]+)?\s*\]""", re.I
)
_MEDIA = re.compile(r"\[\s*(image|gallery)\s+([0-9]+)(?:\s+([0-9]+))?\s*\]", re.I)
_CODES = re.compile(
    r"\[\s*(?:/?(?:faq|q|question|a|answer|stats)|stat\s+[^\]]+|/stat|blog\s+\d+)\s*\]", re.I
)


def _measure(raw_html, positions):
    from .product_markers import without_markers

    html = without_markers(_EMBEDDED.sub(" ", raw_html or ""))
    images = 0
    in_heading = False

    def replace(match):
        nonlocal images, in_heading
        token = match.group()
        if token.startswith("<"):
            if re.match(r"</?h[2-5]\b", token, re.I):
                in_heading = not token.startswith("</")
            if re.match(r"<img\b", token, re.I):
                images += 1
            return " "
        media = _MEDIA.fullmatch(token)
        kind, first, last = media.groups()
        if (kind.lower() == "gallery") != bool(last):
            return token
        if in_heading or len(first) > 18 or len(last or "") > 18:
            return " "
        start, end = int(first), int(last or first)
        if start == end:
            images += int(positions is None or start in positions)
        elif start < end:
            # Never expand a user-provided range into a list.
            count = end - start + 1 if positions is None else sum(start <= p <= end for p in positions)
            if count >= 2:
                images += count
        return " "

    text = _TOKEN.sub(replace, html)
    text = _CODES.sub(" ", FA_ICON_MARKER_RE.sub(" ", text))
    return " ".join(unescape(text).split()), images


def plain_text_from_rich_html(raw_html: str | None) -> str:
    return _measure(raw_html, None)[0]


def calculate_reading_time_minutes(
    raw_html, *, speed_wpm=DEFAULT_READING_SPEED_WPM, positions=None, cards=0, image_seconds=IMAGE_SECONDS
):
    if speed_wpm <= 0:
        raise ValueError("speed_wpm must be positive")
    if image_seconds < 0 or cards < 0:
        raise ValueError("image_seconds and cards cannot be negative")
    text, images = _measure(raw_html, positions)
    return math.ceil(
        (len(text.split()) * 60 + (images + cards) * image_seconds * speed_wpm) / (60 * speed_wpm)
    )


def article_minutes(article):
    html = article.rich_content or ""
    positions = set()
    if article.pk and _MEDIA.search(html):
        positions = set(article.inline_images.exclude(image="").values_list("position", flat=True))
    cards = 0
    if "product" in html.lower():
        from ..product_embed import visible_count

        cards = visible_count(html)
    return calculate_reading_time_minutes(html, positions=positions, cards=cards)
