"""Django adapter that only accounts for available images and public product cards."""

from .conf import option
from .content.reading_time import (
    _MEDIA,
    DEFAULT_READING_SPEED_WPM,
    IMAGE_SECONDS,
    calculate_reading_time_minutes,
)


def article_minutes(article):
    html = article.rich_content or ""
    positions = set()
    if article.pk and _MEDIA.search(html):
        positions = set(article.inline_images.exclude(image="").values_list("position", flat=True))
    cards = 0
    if "product" in html.lower():
        from .product_embed import visible_count

        cards = visible_count(html)
    return calculate_reading_time_minutes(
        html,
        positions=positions,
        cards=cards,
        speed_wpm=option("WORDS_PER_MINUTE", DEFAULT_READING_SPEED_WPM),
        image_seconds=option("IMAGE_SECONDS", IMAGE_SECONDS),
    )
