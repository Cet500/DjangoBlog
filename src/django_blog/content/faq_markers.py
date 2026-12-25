"""Render [faq] question and answer markers as expandable article items.

Contract:
- stored HTML keeps the markers; replacement happens at render time;
- a block is [faq] ... [/faq] with one or more [q]...[/q] [a]...[/a] pairs;
- [question] and [answer] are accepted as aliases of [q] and [a];
- tags are case-insensitive and may contain spaces;
- the public HTML is <details>/<summary>, so an item opens and closes without script;
- a block inside h2-h5 is removed and not rendered;
- a block that occupies whole paragraphs replaces those paragraphs;
- a block inside a paragraph with other text is lifted out of the <p>;
- a closed block with no valid pair is removed;
- leftover faq/q/a tags are stripped and the surrounding text stays;
- headings inside a stored FAQ block stay out of the TOC.
"""

from __future__ import annotations

import re

from .marker_html import is_inside_heading, is_inside_open_p

FAQ_OPEN_RE = re.compile(r"\[\s*faq\s*\]", re.IGNORECASE)
FAQ_CLOSE_RE = re.compile(r"\[\s*/\s*faq\s*\]", re.IGNORECASE)
FAQ_TAG_RE = re.compile(
    r"\[\s*/?\s*(?:faq|question|answer|q|a)\s*\]",
    re.IGNORECASE,
)
_PAIR_TAG_RE = re.compile(
    r"\[\s*(/?)\s*(question|answer|q|a)\s*\]",
    re.IGNORECASE,
)
_P_OPEN_TAIL_RE = re.compile(r"<p(?:\s[^>]*)?>\s*$", re.IGNORECASE | re.DOTALL)
_P_CLOSE_HEAD_RE = re.compile(r"\s*</p>", re.IGNORECASE)
_EMPTY_P_RE = re.compile(r"<p(?:\s[^>]*)?>\s*</p>", re.IGNORECASE)
_BLOCK_BREAK_RE = re.compile(
    r"</?(?:p|div|h[2-5]|ul|ol|li|blockquote|pre|table|thead|tbody|tr|th|td|hr)\b[^>]*>",
    re.IGNORECASE,
)
_TAG_RE = re.compile(r"<[^>]+>")
_P_OPEN_RE = re.compile(r"<p\b", re.IGNORECASE)
_P_CLOSE_RE = re.compile(r"</p\s*>", re.IGNORECASE)


def faq_block_ranges(html: str | None) -> list[tuple[int, int]]:
    """Closed [faq]...[/faq] spans in stored HTML."""
    if not html:
        return []
    ranges: list[tuple[int, int]] = []
    position = 0
    while True:
        opened = FAQ_OPEN_RE.search(html, position)
        if opened is None:
            break
        closed = FAQ_CLOSE_RE.search(html, opened.end())
        if closed is None:
            break
        ranges.append((opened.start(), closed.end()))
        position = closed.end()
    return ranges


def is_inside_faq_block(html: str, pos: int) -> bool:
    return any(start <= pos < end for start, end in faq_block_ranges(html))


def replace_faq_markers(html: str | None, *, css_class: str = "blog-faq") -> str:
    if not html:
        return ""

    result = html
    ranges = faq_block_ranges(result)
    for start, end in reversed(ranges):
        opened = FAQ_OPEN_RE.search(result, start)
        closed = FAQ_CLOSE_RE.search(result, start)
        if opened is None or closed is None:
            continue
        if is_inside_heading(result, opened.start()):
            result = result[:start] + result[end:]
            continue
        span_start, span_end = _expand_block_span(result, opened, closed)
        inner = result[opened.end() : closed.start()]
        replacement = _render_faq_block(inner, css_class=css_class)
        if replacement and is_inside_open_p(result, span_start):
            replacement = f"</p>{replacement}<p>"
        result = result[:span_start] + replacement + result[span_end:]

    return FAQ_TAG_RE.sub("", result)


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


def _render_faq_block(inner: str, *, css_class: str) -> str:
    pairs, leftover = _extract_pairs(inner)
    items: list[str] = []
    for question, answer in pairs:
        question_html = _clean_question(question)
        answer_html = _clean_answer(answer)
        if not question_html or not _plain_text(answer_html):
            continue
        items.append(
            f'<details class="{css_class}__item">'
            f'<summary class="{css_class}__question">{question_html}</summary>'
            f'<div class="{css_class}__answer">'
            f'<div class="{css_class}__answer-inner">{answer_html}</div>'
            "</div>"
            "</details>"
        )
    leftover_html = _clean_answer(leftover)
    if not items:
        return leftover_html if _plain_text(leftover_html) else ""
    block = f'<div class="{css_class}">{"".join(items)}</div>'
    if _plain_text(leftover_html):
        return block + leftover_html
    return block


def _extract_pairs(inner: str) -> tuple[list[tuple[str, str]], str]:
    pairs: list[tuple[str, str]] = []
    leftover_parts: list[str] = []
    position = 0
    pending_question: str | None = None
    mode: str | None = None
    mode_start = 0

    for match in _PAIR_TAG_RE.finditer(inner):
        closing = bool(match.group(1))
        kind = match.group(2).lower()
        is_question = kind in {"q", "question"}
        if mode is None:
            leftover_parts.append(inner[position : match.start()])
            if not closing:
                mode = "q" if is_question else "a"
                mode_start = match.end()
            position = match.end()
            continue
        if closing and ((mode == "q" and is_question) or (mode == "a" and not is_question)):
            chunk = inner[mode_start : match.start()]
            if mode == "q":
                pending_question = chunk
            elif pending_question is not None:
                pairs.append((pending_question, chunk))
                pending_question = None
            mode = None
            position = match.end()
            continue
        # Mismatched tag inside an open pair stays part of that pair text.
        position = match.end()

    if mode is not None:
        leftover_parts.append(inner[mode_start:])
    else:
        leftover_parts.append(inner[position:])
    if pending_question is not None:
        leftover_parts.append(pending_question)
    return pairs, "".join(leftover_parts)


def _clean_question(raw: str) -> str:
    text = _BLOCK_BREAK_RE.sub(" ", raw or "")
    text = FAQ_TAG_RE.sub("", text)
    text = re.sub(r"(?:\s|&nbsp;)+", " ", text)
    return text.strip()


def _clean_answer(raw: str) -> str:
    html = FAQ_TAG_RE.sub("", raw or "")
    html = _EMPTY_P_RE.sub("", html)
    html = html.strip()
    if not html:
        return ""
    html = _repair_paragraphs(html)
    html = _EMPTY_P_RE.sub("", html)
    return html.strip()


def _repair_paragraphs(html: str) -> str:
    first_open = _P_OPEN_RE.search(html)
    first_close = _P_CLOSE_RE.search(html)
    if first_close and (first_open is None or first_close.start() < first_open.start()):
        html = "<p>" + html
    last_open = None
    for match in _P_OPEN_RE.finditer(html):
        last_open = match
    last_close = None
    for match in _P_CLOSE_RE.finditer(html):
        last_close = match
    if last_open and (last_close is None or last_open.start() > last_close.start()):
        html += "</p>"
    if not _TAG_RE.search(html):
        return f"<p>{html}</p>"
    return html


def _plain_text(html: str) -> str:
    text = _TAG_RE.sub(" ", html or "")
    return " ".join(text.split())
