"""Find article card references only in eligible HTML text nodes."""

import re
from collections import namedtuple

Reference = namedtuple("Reference", "start end model pk")
KEY = re.compile(r"([a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*)\s+([1-9][0-9]{0,18})", re.I | re.ASCII)
TOKEN = re.compile(
    r"""<!--.*?-->|<(/?)([a-z][\w:-]*)\b(?:[^<>"']|"[^"]*"|'[^']*')*>"""
    r"|\[\s*product\b([^\]<]*)\]",
    re.I | re.S,
)
PROTECTED = {"pre", "code", "script", "style", "textarea", "a"}


def parse_key(value):
    match = KEY.fullmatch(value.strip())
    if not match or int(match[2]) > 9223372036854775807:
        return "", 0
    return match[1].lower(), int(match[2])


def references(html):
    protected = []
    heading = False
    for token in TOKEN.finditer(html):
        closing, tag, body = token.groups()
        if tag:
            tag = tag.lower()
            if tag in PROTECTED:
                if closing and protected and protected[-1] == tag:
                    protected.pop()
                elif not closing and not token[0].endswith("/>"):
                    protected.append(tag)
            elif not protected and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                heading = not closing
        elif body is not None and not protected:
            model, pk = parse_key(body) if not heading else ("", 0)
            yield Reference(token.start(), token.end(), model, pk)


def without_markers(html):
    if not html or "product" not in html.lower():
        return html
    parts, last = [], 0
    for ref in references(html):
        parts.append(html[last : ref.start])
        last = ref.end
    parts.append(html[last:])
    return " ".join(parts)
