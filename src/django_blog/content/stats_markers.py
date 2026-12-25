"""Render [stats] number blocks in article HTML.

Contract:
- stored HTML keeps the markers; replacement happens at render time;
- a block is [stats] ... [/stats] with one or more [stat VALUE]label[/stat] items;
- a block shows at most 4 items; later items in the same block are dropped;
- VALUE is the text inside the opening tag, label is the text until [/stat];
- tags are case-insensitive and may contain spaces;
- a block inside h2-h5 is removed and not rendered;
- a block that occupies whole paragraphs replaces those paragraphs;
- a block inside a paragraph with other text is lifted out of the <p>;
- a closed block with no valid item is removed;
- leftover stats/stat tags are stripped and the surrounding text stays;
- headings inside a stored stats block stay out of the TOC.
"""

from __future__ import annotations

import re
from html import escape, unescape

from .marker_html import is_inside_heading, is_inside_open_p

MAX_STATS_ITEMS = 4
STATS_OPEN_RE = re.compile(r"\[\s*stats\s*\]", re.IGNORECASE)
STATS_CLOSE_RE = re.compile(r"\[\s*/\s*stats\s*\]", re.IGNORECASE)
STATS_TAG_RE = re.compile(
    r"\[\s*/\s*stats\s*\]|\[\s*stats\s*\]|\[\s*/\s*stat\s*\]|\[\s*stat\b[^\]]*\]",
    re.IGNORECASE,
)
_STAT_OPEN_RE = re.compile(r"\[\s*stat\s+([^\]]+?)\s*\]", re.IGNORECASE)
_STAT_CLOSE_RE = re.compile(r"\[\s*/\s*stat\s*\]", re.IGNORECASE)
_P_OPEN_TAIL_RE = re.compile(r"<p(?:\s[^>]*)?>\s*$", re.IGNORECASE | re.DOTALL)
_P_CLOSE_HEAD_RE = re.compile(r"\s*</p>", re.IGNORECASE)
_BLOCK_BREAK_RE = re.compile(
    r"</?(?:p|div|h[2-5]|ul|ol|li|blockquote|pre|table|thead|tbody|tr|th|td|hr)\b[^>]*>",
    re.IGNORECASE,
)
_TAG_RE = re.compile(r"<[^>]+>")


def stats_block_ranges(html: str | None) -> list[tuple[int, int]]:
    """Closed [stats]...[/stats] spans in stored HTML."""
    if not html:
        return []
    ranges: list[tuple[int, int]] = []
    position = 0
    while True:
        opened = STATS_OPEN_RE.search(html, position)
        if opened is None:
            break
        closed = STATS_CLOSE_RE.search(html, opened.end())
        if closed is None:
            break
        ranges.append((opened.start(), closed.end()))
        position = closed.end()
    return ranges


def replace_stats_markers(html: str | None, *, css_class: str = "blog-stats") -> str:
    if not html:
        return ""

    result = html
    ranges = stats_block_ranges(result)
    for start, end in reversed(ranges):
        opened = STATS_OPEN_RE.search(result, start)
        closed = STATS_CLOSE_RE.search(result, start)
        if opened is None or closed is None:
            continue
        if is_inside_heading(result, opened.start()):
            result = result[:start] + result[end:]
            continue
        span_start, span_end = _expand_block_span(result, opened, closed)
        inner = result[opened.end() : closed.start()]
        replacement = _render_stats_block(inner, css_class=css_class)
        if replacement and is_inside_open_p(result, span_start):
            replacement = f"</p>{replacement}<p>"
        result = result[:span_start] + replacement + result[span_end:]

    return STATS_TAG_RE.sub("", result)


def _expand_block_span(
    html: str,
    opened: re.Match[str],
    closed: re.Match[str],
) -> tuple[int, int]:
    whole = _paragraph_only_span(html, opened.start(), closed.end())
    if whole is not None:
        return whole
    start = opened.start()
    end = closed.end()
    open_para = _paragraph_only_span(html, opened.start(), opened.end())
    close_para = _paragraph_only_span(html, closed.start(), closed.end())
    if open_para is not None:
        start = open_para[0]
    if close_para is not None:
        end = close_para[1]
    return start, end


def _paragraph_only_span(html: str, start: int, end: int) -> tuple[int, int] | None:
    lead = _P_OPEN_TAIL_RE.search(html[:start])
    if lead is None:
        return None
    tail = _P_CLOSE_HEAD_RE.match(html[end:])
    if tail is None:
        return None
    return lead.start(), end + tail.end()


def _render_stats_block(inner: str, *, css_class: str) -> str:
    items: list[str] = []
    position = 0
    while True:
        opened = _STAT_OPEN_RE.search(inner, position)
        if opened is None:
            break
        closed = _STAT_CLOSE_RE.search(inner, opened.end())
        if closed is None:
            break
        value = _clean_value(opened.group(1))
        label = _clean_label(inner[opened.end() : closed.start()])
        if value and _plain_text(label):
            items.append(
                f'<div class="{css_class}__item">'
                f'<p class="{css_class}__value">{escape(value)}</p>'
                f'<p class="{css_class}__label">{label}</p>'
                "</div>"
            )
            if len(items) >= MAX_STATS_ITEMS:
                break
        position = closed.end()
    if not items:
        return ""
    return f'<div class="{css_class}">{"".join(items)}</div>'


def _clean_value(raw: str) -> str:
    text = _TAG_RE.sub(" ", raw or "")
    text = STATS_TAG_RE.sub(" ", text)
    return unescape(" ".join(text.split()))


def _clean_label(raw: str) -> str:
    text = _BLOCK_BREAK_RE.sub(" ", raw or "")
    text = STATS_TAG_RE.sub("", text)
    text = re.sub(r"(?:\s|&nbsp;)+", " ", text)
    return text.strip()


def _plain_text(html: str) -> str:
    text = _TAG_RE.sub(" ", html or "")
    return " ".join(text.split())
