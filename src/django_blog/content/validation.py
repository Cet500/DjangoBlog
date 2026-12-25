"""Strict authoring checks, separate from forgiving rendering of older articles."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Collection

from .blog_embed import MAX_BLOG_EMBEDS
from .fa_markers import FA_ICON_MARKER_RE
from .identifiers import marker_number
from .product_markers import parse_key
from .stats_markers import MAX_STATS_ITEMS


@dataclass(frozen=True)
class Limits:
    articles: int = MAX_BLOG_EMBEDS
    products: int = 5
    stats: int = MAX_STATS_ITEMS


class MarkerError(ValueError):
    """The editor can display this message next to the article body."""


_TOKEN = re.compile(
    r"\[\s*(/?)\s*(faq|question|answer|q|a|stats|stat|product|blog|image|gallery|fa)\b([^\]]*)\]", re.I
)
_PROTECTED = {"code", "pre", "script", "style", "textarea"}
_ALIAS = {"question": "q", "answer": "a"}


class _Checker(HTMLParser):
    def __init__(self, models, positions, limits):
        super().__init__(convert_charrefs=False)
        self.models = models
        self.positions = positions
        self.limits = limits
        self.protected = []
        self.heading = False
        self.block = self.item = None
        self.next_item = None
        self.count = self.articles = self.products = 0
        self.has_text = False

    def handle_starttag(self, tag, attrs):
        if tag in _PROTECTED:
            self.protected.append(tag)
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading = True

    def handle_endtag(self, tag):
        if self.protected and tag == self.protected[-1]:
            self.protected.pop()
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading = False

    def handle_entityref(self, name):
        if self.item and name != "nbsp":
            self.has_text = True

    def handle_charref(self, name):
        self.handle_entityref(name)

    def handle_data(self, data):
        if self.protected:
            return
        start = 0
        for match in _TOKEN.finditer(data):
            if self.item and data[start : match.start()].strip():
                self.has_text = True
            start = match.end()
            closing, name, value = match.groups()
            name = _ALIAS.get(name.lower(), name.lower())
            value = value.strip()
            if self.heading and name != "fa":
                raise MarkerError(f"Move [{name}] out of the heading.")
            if closing:
                self._end(name, value)
            elif name == "fa":
                if not FA_ICON_MARKER_RE.fullmatch(match[0]):
                    raise MarkerError("Invalid icon name.")
            elif name in {"faq", "stats"}:
                if self.block or value:
                    raise MarkerError(f"Invalid or nested [{name}] block.")
                self.block, self.count = name, 0
                self.next_item = "q" if name == "faq" else "stat"
            elif name in {"q", "a", "stat"}:
                if self.item or self.next_item != name or bool(value) != (name == "stat"):
                    raise MarkerError(f"Unexpected [{name}] or missing value.")
                self.item, self.has_text = name, False
            else:
                self._single(name, value)
        if self.item and data[start:].strip():
            self.has_text = True

    def _end(self, name, value):
        if value:
            raise MarkerError(f"Unexpected value in [/{name}].")
        if self.item == name:
            if not self.has_text:
                raise MarkerError(f"Empty [{name}] item.")
            self.item = None
            if name == "stat":
                self.count += 1
                if self.count > self.limits.stats:
                    raise MarkerError(f"At most {self.limits.stats} statistics per block.")
            else:
                self.count += int(name == "a")
                self.next_item = "a" if name == "q" else "q"
        elif self.block == name and not self.item and self.next_item != "a" and self.count:
            self.block = self.next_item = None
        else:
            raise MarkerError(f"Unexpected [/{name}] or incomplete block.")

    def _single(self, name, value):
        if name == "product":
            self.products += 1
            model, pk = parse_key(value)
            if not pk or (self.models is not None and model not in self.models):
                raise MarkerError("Invalid or unregistered product reference.")
            if self.products > self.limits.products:
                raise MarkerError(f"At most {self.limits.products} product cards.")
            return
        numbers = [marker_number(n) for n in value.split()]
        if len(numbers) != (2 if name == "gallery" else 1) or not all(numbers):
            raise MarkerError(f"Expected positive IDs in [{name}].")
        if name == "blog":
            self.articles += 1
            if self.articles > self.limits.articles:
                raise MarkerError(f"At most {self.limits.articles} article cards.")
            return
        start, end = numbers[0], numbers[-1]
        if start > end:
            raise MarkerError("Reversed gallery range.")
        if self.positions is not None:
            available = sum(start <= p <= end for p in self.positions)
            if available < (1 if start == end else 2):
                raise MarkerError(f"Missing media for [{name} {value}].")


def validate(
    html: str,
    *,
    models: Collection[str] | None = None,
    positions: Collection[int] | None = None,
    limits: Limits = Limits(),
) -> None:
    """Check marker syntax and optionally the model allowlist and available image positions.

    This does not resolve database records or replace sanitization.
    """
    checker = _Checker(models, positions, limits)
    checker.feed(html)
    checker.close()
    if checker.block:
        raise MarkerError(f"Unclosed [{checker.block}] block.")
