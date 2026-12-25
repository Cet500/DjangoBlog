"""Table of contents for article HTML.

Stored contract, written on save:
- headings h2-h4 only;
- toc item is a flat dict: level (int), text (plain), anchor (str);
- text has no HTML; [fa ...] stays as a marker and is drawn as an icon when the TOC is shown;
- [image], [gallery], [blog], [faq], [stats], img and figure are removed from headings and from the TOC;
- headings inside a stored [faq]...[/faq] or [stats]...[/stats] block stay out of the TOC and do not get an anchor;
- the anchor is built from the words, without those markers;
- heading ids in stored HTML match toc anchors;
- existing heading ids are replaced;
- empty headings stay unchanged and do not enter the TOC;
- duplicate anchors get -2, -3, ...;
- a heading that cannot be slugified gets section-N.
"""

from __future__ import annotations

import re
from html import escape, unescape

try:
    from django.utils.safestring import mark_safe
except ImportError:  # pragma: no cover - shared tests can run without Django

    def mark_safe(value: str) -> str:
        return value


_HEADING_RE = re.compile(r"<h([2-4])([^>]*)>(.*?)</h\1>", re.IGNORECASE | re.DOTALL)
_BLOCK_MARKER_RE = re.compile(
    r"\[\s*(?:image\s+\d+|gallery\s+\d+\s+\d+|blog\s+\d+|product\b[^\]]*)\s*\]",
    re.IGNORECASE,
)
_FAQ_MARKER_RE = re.compile(
    r"\[\s*/?\s*(?:faq|question|answer|q|a)\s*\]",
    re.IGNORECASE,
)
_FAQ_OPEN_RE = re.compile(r"\[\s*faq\s*\]", re.IGNORECASE)
_FAQ_CLOSE_RE = re.compile(r"\[\s*/\s*faq\s*\]", re.IGNORECASE)
_STATS_MARKER_RE = re.compile(
    r"\[\s*/\s*stats\s*\]|\[\s*stats\s*\]|\[\s*/\s*stat\s*\]|\[\s*stat\b[^\]]*\]",
    re.IGNORECASE,
)
_STATS_OPEN_RE = re.compile(r"\[\s*stats\s*\]", re.IGNORECASE)
_STATS_CLOSE_RE = re.compile(r"\[\s*/\s*stats\s*\]", re.IGNORECASE)
_FA_MARKER_RE = re.compile(
    r"\[\s*fa(?:\s+(solid|regular|brands?))?\s+([a-z0-9-]{1,64})\s*\]",
    re.IGNORECASE,
)
_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_FIGURE_RE = re.compile(r"<figure\b[^>]*>.*?</figure>", re.IGNORECASE | re.DOTALL)
_ID_ATTR_RE = re.compile(r"""\sid\s*=\s*(".*?"|'.*?'|[^\s>]+)""", re.IGNORECASE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")

_CYRILLIC_MAP = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "e",
    "ж": "zh",
    "з": "z",
    "и": "i",
    "й": "i",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "kh",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "shch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
}


def strip_heading_blocks(inner_html: str | None, *, preserve_spacing=False) -> str:
    """Drop pictures, galleries, article cards and FAQ markers from a heading."""
    if not inner_html:
        return ""
    cleaned = _FIGURE_RE.sub(" ", inner_html)
    cleaned = _IMG_TAG_RE.sub(" ", cleaned)
    cleaned = _BLOCK_MARKER_RE.sub(" ", cleaned)
    cleaned = _strip_marker_blocks(cleaned, _faq_ranges)
    cleaned = _FAQ_MARKER_RE.sub(" ", cleaned)
    cleaned = _strip_marker_blocks(cleaned, _stats_ranges)
    cleaned = _STATS_MARKER_RE.sub(" ", cleaned)
    return cleaned if preserve_spacing else " ".join(cleaned.split())


def plain_heading_text(inner_html: str | None) -> str:
    if not inner_html:
        return ""
    text = _TAG_RE.sub(" ", strip_heading_blocks(inner_html))
    text = _FA_MARKER_RE.sub(" ", text)
    text = unescape(text)
    return " ".join(text.split())


def toc_label_text(inner_html: str | None) -> str:
    """TOC words, with [fa ...] kept so the icon can be drawn later."""
    if not inner_html:
        return ""
    text = _TAG_RE.sub(" ", strip_heading_blocks(inner_html))
    text = unescape(text)
    return " ".join(text.split())


def _fa_icon_tag(match: re.Match[str]) -> str:
    style_raw = (match.group(1) or "solid").strip().lower()
    icon_raw = (match.group(2) or "").strip().lower()
    if not icon_raw:
        return ""
    style = "brands" if style_raw in {"brand", "brands"} else style_raw
    if style not in {"solid", "regular", "brands"}:
        style = "solid"
    icon_name = icon_raw[3:] if icon_raw.startswith("fa-") else icon_raw
    if not icon_name:
        return ""
    return f'<i class="fa-{style} fa-{icon_name} toc-fa" aria-hidden="true"></i>'


def toc_label_html(text: str | None):
    """Escape a TOC label and turn [fa ...] into a small icon."""
    cleaned = " ".join(_FAQ_MARKER_RE.sub(" ", _BLOCK_MARKER_RE.sub(" ", text or "")).split())
    parts: list[str] = []
    position = 0
    for match in _FA_MARKER_RE.finditer(cleaned):
        parts.append(escape(cleaned[position : match.start()]))
        parts.append(_fa_icon_tag(match))
        position = match.end()
    parts.append(escape(cleaned[position:]))
    return mark_safe("".join(parts))


def slugify_heading(text: str) -> str:
    lowered = text.lower()
    transliterated = "".join(_CYRILLIC_MAP.get(char, char) for char in lowered)
    slug = _NON_SLUG_RE.sub("-", transliterated).strip("-")
    return slug


def build_toc_and_anchors(
    html: str | None, *, preserve_spacing=False
) -> tuple[str, list[dict[str, str | int]]]:
    if not html:
        return "", []

    seen: dict[str, int] = {}
    assigned: set[str] = set()
    toc: list[dict[str, str | int]] = []
    faq_ranges = _faq_ranges(html) + _stats_ranges(html)
    pieces: list[str] = []
    cursor = 0

    for match in _HEADING_RE.finditer(html):
        pieces.append(html[cursor : match.start()])
        level = int(match.group(1))
        attrs = match.group(2) or ""
        if _inside_ranges(match.start(), faq_ranges):
            pieces.append(match.group(0))
            cursor = match.end()
            continue
        inner = strip_heading_blocks(match.group(3) or "", preserve_spacing=preserve_spacing)
        text = toc_label_text(inner)
        slug_text = plain_heading_text(inner)
        if not text and not slug_text:
            pieces.append(f"<h{level}{attrs}>{inner}</h{level}>")
            cursor = match.end()
            continue

        base = slugify_heading(slug_text) or f"section-{len(toc) + 1}"
        count = seen.get(base, 0) + 1
        anchor = base if count == 1 else f"{base}-{count}"
        while anchor in assigned:
            count += 1
            anchor = f"{base}-{count}"
        seen[base] = count
        assigned.add(anchor)

        toc.append({"level": level, "text": text, "anchor": anchor})
        cleaned_attrs = _ID_ATTR_RE.sub("", attrs)
        pieces.append(f'<h{level}{cleaned_attrs} id="{anchor}">{inner}</h{level}>')
        cursor = match.end()

    pieces.append(html[cursor:])
    return "".join(pieces), toc


def _strip_marker_blocks(html: str, ranges_of) -> str:
    ranges = ranges_of(html)
    if not ranges:
        return html
    pieces: list[str] = []
    cursor = 0
    for start, end in ranges:
        pieces.append(html[cursor:start])
        pieces.append(" ")
        cursor = end
    pieces.append(html[cursor:])
    return "".join(pieces)


def _faq_ranges(html: str) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    position = 0
    while True:
        opened = _FAQ_OPEN_RE.search(html, position)
        if opened is None:
            break
        closed = _FAQ_CLOSE_RE.search(html, opened.end())
        if closed is None:
            break
        ranges.append((opened.start(), closed.end()))
        position = closed.end()
    return ranges


def _stats_ranges(html: str) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    position = 0
    while True:
        opened = _STATS_OPEN_RE.search(html, position)
        if opened is None:
            break
        closed = _STATS_CLOSE_RE.search(html, opened.end())
        if closed is None:
            break
        ranges.append((opened.start(), closed.end()))
        position = closed.end()
    return ranges


def _inside_ranges(pos: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= pos < end for start, end in ranges)
