"""Font Awesome markers in article HTML.

Contract:
- [fa plus] -> <i class="fa-solid fa-plus" aria-hidden="true"></i>
- [fa solid plus], [fa regular circle-check], [fa brands telegram]
- brand and brands both mean brands
- a leading fa- on the icon name is stripped
- stored HTML keeps the marker; replacement happens at render time
"""

from __future__ import annotations

import re

FA_ICON_MARKER_RE = re.compile(
    r"\[\s*fa(?:\s+(solid|regular|brands?))?\s+([a-z0-9-]{1,64})\s*\]",
    re.IGNORECASE,
)


def replace_fa_icon_markers(raw_html: str | None) -> str:
    if not raw_html:
        return ""

    def _replace(match: re.Match[str]) -> str:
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
        return f'<i class="fa-{style} fa-{icon_name}" aria-hidden="true"></i>'

    return FA_ICON_MARKER_RE.sub(_replace, raw_html)
