"""HTML sanitizer for stored rich text.

Contract:
- convert h1 to h2 and h6 to h5 before bleach;
- allow h2-h5, lists, tables, links and images;
- allow colspan/rowspan on cells and start on ordered lists;
- strip class attributes, disallowed tags, attributes, protocols and CSS;
- keep target=_blank, and ensure rel includes noopener noreferrer;
- heading ids are not kept here: TOC writes them after sanitising.
"""

from __future__ import annotations

import re

import bleach
from bleach.css_sanitizer import CSSSanitizer

_ALLOWED_TAGS = [
    "p",
    "br",
    "div",
    "span",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "ul",
    "ol",
    "li",
    "blockquote",
    "h2",
    "h3",
    "h4",
    "h5",
    "hr",
    "pre",
    "code",
    "a",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
]

_ALLOWED_ATTRIBUTES = {
    "*": ["style", "align"],
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "width", "height"],
    "ol": ["start"],
    "td": ["colspan", "rowspan"],
    "th": ["colspan", "rowspan"],
}

_ALLOWED_PROTOCOLS = ["http", "https", "mailto"]

_CSS_SANITIZER = CSSSanitizer(
    allowed_css_properties=[
        "color",
        "background-color",
        "text-align",
        "font-family",
        "font-size",
        "font-weight",
        "font-style",
        "text-decoration",
    ]
)

_OPEN_H1_RE = re.compile(r"<h1\b", re.IGNORECASE)
_CLOSE_H1_RE = re.compile(r"</h1\s*>", re.IGNORECASE)
_OPEN_H6_RE = re.compile(r"<h6\b", re.IGNORECASE)
_CLOSE_H6_RE = re.compile(r"</h6\s*>", re.IGNORECASE)
_A_TAG_RE = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
_ATTR_RE = re.compile(
    r"""([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""",
    re.IGNORECASE,
)
_BLANK_REL_TOKENS = ("noopener", "noreferrer")


def _rename_heading_tags(html: str) -> str:
    html = _OPEN_H1_RE.sub("<h2", html)
    html = _CLOSE_H1_RE.sub("</h2>", html)
    html = _OPEN_H6_RE.sub("<h5", html)
    html = _CLOSE_H6_RE.sub("</h5>", html)
    return html


def _parse_attrs(raw_attrs: str) -> list[tuple[str, str | None]]:
    attrs: list[tuple[str, str | None]] = []
    for match in _ATTR_RE.finditer(raw_attrs):
        name = match.group(1)
        if match.group(2) is not None:
            value = match.group(2)
        elif match.group(3) is not None:
            value = match.group(3)
        elif match.group(4) is not None:
            value = match.group(4)
        else:
            value = None
        attrs.append((name, value))
    return attrs


def _format_attr(name: str, value: str | None) -> str:
    if value is None:
        return name
    return f'{name}="{value}"'


def _ensure_blank_rel(raw_attrs: str) -> str:
    attrs = _parse_attrs(raw_attrs)
    target = ""
    rel_index = None
    rel_value = ""
    for index, (name, value) in enumerate(attrs):
        low = name.lower()
        if low == "target" and value is not None:
            target = value.strip().lower()
        elif low == "rel":
            rel_index = index
            rel_value = value or ""
    if target != "_blank":
        return raw_attrs

    tokens = [token for token in rel_value.split() if token]
    seen = {token.lower() for token in tokens}
    for token in _BLANK_REL_TOKENS:
        if token not in seen:
            tokens.append(token)
            seen.add(token)
    new_rel = " ".join(tokens)
    if rel_index is None:
        attrs.append(("rel", new_rel))
    else:
        rel_name, _old = attrs[rel_index]
        attrs[rel_index] = (rel_name, new_rel)
    rendered = " ".join(_format_attr(name, value) for name, value in attrs)
    return f" {rendered}" if rendered else ""


def _secure_blank_links(html: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        return f"<a{_ensure_blank_rel(match.group(1) or '')}>"

    return _A_TAG_RE.sub(_replace, html)


def sanitize_rich_html(raw_html: str | None) -> str:
    """Clean stored rich HTML and apply the shared heading and link rules."""
    if not raw_html:
        return ""
    renamed = _rename_heading_tags(raw_html)
    cleaned = bleach.clean(
        renamed,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        protocols=_ALLOWED_PROTOCOLS,
        strip=True,
        strip_comments=True,
        css_sanitizer=_CSS_SANITIZER,
    )
    return _secure_blank_links(cleaned)
