"""Render [image N] markers as article figures.

Contract:
- N is the inline image position;
- a missing image removes the marker;
- a marker inside h2-h5 is removed and not rendered;
- a marker that is the only content of a <p> replaces that paragraph;
- a marker inside a paragraph with other text is lifted out of the <p>.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from .identifiers import marker_number
from .marker_html import is_inside_heading, splice_block_replacement

IMAGE_MARKER_RE = re.compile(r"\[\s*image\s+(\d+)\s*\]", re.IGNORECASE)


def replace_image_markers(
    html: str,
    *,
    render_image: Callable[[int], str],
) -> str:
    if not html:
        return ""
    matches = list(IMAGE_MARKER_RE.finditer(html))
    if not matches:
        return html

    result = html
    for match in reversed(matches):
        start, end = match.start(), match.end()
        position = marker_number(match.group(1))
        if not position or is_inside_heading(result, start):
            replacement = ""
        else:
            replacement = render_image(position) or ""
        result = splice_block_replacement(result, start, end, replacement)
    return result
