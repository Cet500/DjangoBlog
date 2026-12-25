"""Placement rules for block markers in article HTML.

Contract:
- a marker inside h2-h5 is removed and not rendered;
- a marker that is the only content of a <p> replaces that paragraph;
- a marker inside a paragraph with other text is lifted out of the <p>.
"""

from __future__ import annotations

import re

_P_OPEN_RE = re.compile(r"<p(?:\s[^>]*)?>", re.IGNORECASE)
_P_CLOSE_RE = re.compile(r"</p\s*>", re.IGNORECASE)
_HEADING_OPEN_RE = re.compile(r"<h([2-5])(?:\s[^>]*)?>", re.IGNORECASE)
_ONLY_MARKER_P_BEFORE_RE = re.compile(r"<p(?:\s[^>]*)?>\s*$", re.IGNORECASE | re.DOTALL)
_ONLY_MARKER_P_AFTER_RE = re.compile(r"\s*</p>", re.IGNORECASE)


def is_inside_heading(html: str, pos: int) -> bool:
    before = html[:pos]
    last_open: re.Match[str] | None = None
    for match in _HEADING_OPEN_RE.finditer(before):
        last_open = match
    if last_open is None:
        return False
    level = last_open.group(1)
    after_open = before[last_open.end() :]
    return re.search(rf"</h{level}\s*>", after_open, re.IGNORECASE) is None


def is_inside_open_p(html: str, pos: int) -> bool:
    before = html[:pos]
    last_open: re.Match[str] | None = None
    for match in _P_OPEN_RE.finditer(before):
        last_open = match
    if last_open is None:
        return False
    after_open = before[last_open.end() :]
    return _P_CLOSE_RE.search(after_open) is None


def paragraph_span_if_only_marker(html: str, start: int, end: int) -> tuple[int, int] | None:
    before = html[:start]
    lead = _ONLY_MARKER_P_BEFORE_RE.search(before)
    if lead is None:
        return None
    tail = _ONLY_MARKER_P_AFTER_RE.match(html[end:])
    if tail is None:
        return None
    return lead.start(), end + tail.end()


def splice_block_replacement(html: str, start: int, end: int, replacement: str) -> str:
    if is_inside_heading(html, start):
        return html[:start] + html[end:]
    para_span = paragraph_span_if_only_marker(html, start, end)
    if para_span is not None:
        p_start, p_end = para_span
        return html[:p_start] + replacement + html[p_end:]
    if replacement and is_inside_open_p(html, start):
        replacement = f"</p>{replacement}<p>"
    return html[:start] + replacement + html[end:]
