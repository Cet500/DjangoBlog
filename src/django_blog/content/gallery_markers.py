"""Render [gallery A B] markers as article carousels.

Contract:
- A and B are inline image positions, inclusive;
- A < B builds a carousel; holes are skipped; fewer than 2 slides removes the marker;
- A == B is the same as [image A];
- A > B is an error and the marker is removed;
- a marker inside h2-h5 is removed and not rendered;
- a carousel and [gallery A A] use the same paragraph splice rules as [blog N] and [image N].
"""

from __future__ import annotations

import re
from collections.abc import Callable

from .identifiers import marker_number
from .marker_html import is_inside_heading, splice_block_replacement

GALLERY_MARKER_RE = re.compile(r"\[\s*gallery\s+(\d+)\s+(\d+)\s*\]", re.IGNORECASE)
MIN_GALLERY_SLIDES = 2


def replace_gallery_markers(
    html: str,
    *,
    render_image: Callable[[int], str],
    render_gallery: Callable[[int, int, int], str],
) -> str:
    if not html:
        return ""
    matches = list(GALLERY_MARKER_RE.finditer(html))
    if not matches:
        return html

    result = html
    gallery_index = len(matches)
    for match in reversed(matches):
        start, end = match.start(), match.end()
        start_pos = marker_number(match.group(1))
        end_pos = marker_number(match.group(2))
        if is_inside_heading(result, start) or not start_pos or start_pos > end_pos:
            replacement = ""
            result = splice_block_replacement(result, start, end, replacement)
        elif start_pos == end_pos:
            replacement = render_image(start_pos) or ""
            result = splice_block_replacement(result, start, end, replacement)
        else:
            replacement = render_gallery(start_pos, end_pos, gallery_index) or ""
            result = splice_block_replacement(result, start, end, replacement)
        gallery_index -= 1
    return result
