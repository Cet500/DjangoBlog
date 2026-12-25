"""Load only registered public objects. No model lookup from user input."""

from collections import defaultdict
from html import unescape
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .conf import option, product_registry
from .content.pipeline import replace_objects
from .content.product_markers import references


def limit():
    return max(0, option("PRODUCT_LIMIT", getattr(settings, "BLOG_PRODUCT_EMBED_LIMIT", 5)))


def mapped(obj, field):
    if callable(field):
        return field(obj)
    if isinstance(field, dict):
        return {key: mapped(obj, value) for key, value in field.items()}
    for part in field.split("."):
        if obj is None:
            return None
        obj = getattr(obj, part, None)
        if callable(obj):
            obj = obj()
    return obj


def card_data(obj, config):
    card = {}
    for key, field in config["fields"].items():
        try:
            card[key] = mapped(obj, field)
        except ObjectDoesNotExist:
            card[key] = None
    if not card.get("title") or not card.get("url"):
        return None
    try:
        url = urlsplit(str(card["url"]).strip())
    except ValueError:
        return None
    if url.scheme and (url.scheme not in {"http", "https"} or not url.netloc):
        return None
    if card.get("description"):
        text = " ".join(unescape(strip_tags(str(card["description"]))).split())
        if len(text) > 160:
            text = (text[:161].rsplit(" ", 1)[0] or text[:160])[:160].rstrip(".,;:") + "…"
        card["description"] = text
    return card


def resolve(keys):
    products = product_registry()

    grouped = defaultdict(set)
    slots = 0
    for model, pk in keys:
        if model in products and slots < limit():
            grouped[model].add(pk)
            slots += 1
    cards = {}
    for model, ids in grouped.items():
        config = products[model]
        for obj in config["queryset"]().filter(pk__in=ids):
            data = card_data(obj, config)
            if data:
                cards[model, obj.pk] = data
    return cards


def render_cards(keys):
    products = product_registry()

    cards = resolve(keys)
    rendered = {
        key: render_to_string(products[key[0]]["template"], {"card": data}).strip()
        for key, data in cards.items()
    }
    position = 0
    for key in keys:
        if key[0] in products:
            position += 1
        yield rendered.get(key, "") if position <= limit() else ""


def replace_products(html):
    if not html or "product" not in html.lower():
        return html
    return replace_objects(html, render_cards)


def visible_count(html):
    if not html or "product" not in html.lower():
        return 0
    products = product_registry()

    keys = [(r.model, r.pk) for r in references(html) if r.model in products][: limit()]
    cards = resolve(keys)
    return sum(key in cards for key in keys)
