"""Parse JSON and multipart article documents without persisting uploads."""

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

from django.core.exceptions import (
    RequestDataTooBig,
    TooManyFieldsSent,
    TooManyFilesSent,
)
from django.core.files.base import ContentFile
from django.http.multipartparser import MultiPartParserError
from PIL import Image, UnidentifiedImageError

from django_blog.contracts import format_utc, parse_publish_at


class Problem(ValueError):
    def __init__(self, message, field=None, *, status=422, code="VALIDATION_ERROR"):
        self.status = status
        self.error = {"code": code, "message": message}
        if field:
            self.error["field"] = field
        super().__init__(message)


def invalid_json(*args):
    raise Problem("Expected a JSON object with unique keys.", status=400, code="INVALID_REQUEST")


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            invalid_json()
        result[key] = value
    return result


def require_keys(document, allowed, field=""):
    if not isinstance(document, dict):
        raise Problem("Expected an object.", field)
    extra = set(document) - allowed
    if extra:
        raise Problem("Unknown field.", field + sorted(extra)[0])


def read_document(request):
    try:
        if int(request.META.get("CONTENT_LENGTH") or "0") > 32 * 1024 * 1024:
            raise RequestDataTooBig
        if request.content_type == "application/json":
            raw = request.body
            files = {}
        elif request.method == "POST" and request.content_type == "multipart/form-data":
            parts = request.POST.getlist("article") + request.FILES.getlist("article")
            if len(parts) != 1 or set(request.POST) - {"article"}:
                raise Problem("Supply a single article JSON part.", status=400, code="INVALID_REQUEST")
            raw = parts[0] if isinstance(parts[0], str) else parts[0].read(262145)
            files = {}
            for name in set(request.FILES) - {"article"}:
                if len(request.FILES.getlist(name)) != 1:
                    raise Problem("Duplicate file part.", name)
                files[name] = request.FILES[name]
        else:
            raise Problem("Use JSON or multipart/form-data.", status=415, code="UNSUPPORTED_MEDIA_TYPE")
        if isinstance(raw, str):
            raw = raw.encode()
        if len(raw) > 262144:
            raise RequestDataTooBig
        doc = json.loads(raw.decode("utf8"), object_pairs_hook=object_pairs, parse_constant=invalid_json)
        if not isinstance(doc, dict):
            invalid_json()
        # Reject unpaired Unicode surrogates and invalid numeric constants.
        json.dumps(doc, ensure_ascii=False, allow_nan=False).encode()
    except Problem:
        raise
    except (RequestDataTooBig, TooManyFilesSent, TooManyFieldsSent):
        raise Problem("Publication package is too large.", status=413, code="PAYLOAD_TOO_LARGE")
    except (UnicodeError, ValueError, RecursionError, MultiPartParserError):
        invalid_json()
    if "publish_at" in doc:
        try:
            deadline = parse_publish_at(doc["publish_at"])
        except ValueError as exc:
            raise Problem(str(exc), "publish_at") from exc
        doc["publish_at"] = format_utc(deadline) if deadline else None
    return doc, files


def fingerprint(doc, files):
    hashes = {}
    for name, file in files.items():
        digest = sha256()
        for block in file.chunks():
            digest.update(block)
        file.seek(0)
        hashes[name] = digest.hexdigest()
    data = json.dumps([doc, hashes], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


def text(value, key, maximum, *, required=False):
    if (
        not isinstance(value, str)
        or len(value) > maximum
        or "\0" in value
        or (required and not value.strip())
    ):
        raise Problem(f"Expected text up to {maximum} characters.", key)
    return value.strip()


def positive(value, key, maximum=2**63 - 1):
    if type(value) is not int or not (1 <= value <= maximum):
        raise Problem("Expected a positive integer in range.", key)
    return value


def sequence(document, key, limit, *, ids=False):
    value = document[key]
    if not isinstance(value, list) or len(value) > limit:
        raise Problem(f"Expected at most {limit} distinct values.", key)
    entries = []
    for i, raw in enumerate(value):
        field = f"{key}.{i}"
        item = positive(raw, field) if ids else text(raw, field, 255, required=True)
        if item in entries:
            raise Problem("Duplicate value.", field)
        entries.append(item)
    return entries


@dataclass
class Uploads:
    main: dict
    inline: list


def _image(upload, name):
    if upload.size > 10 * 1024 * 1024:
        raise Problem("Image exceeds 10 MiB.", name, status=413, code="PAYLOAD_TOO_LARGE")
    raw = upload.read()
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "WEBP", "PNG"]) as image:
            if max(image.size) > 8192 or image.width * image.height > 24000000:
                raise Problem("Image is too large.", name, code="INVALID_IMAGE")
            image.verify()
        with Image.open(BytesIO(raw), formats=["JPEG", "WEBP", "PNG"]) as image:
            image.load()
            suffix = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image.format]
    except Problem:
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise Problem("Expected a JPEG, PNG or WebP image.", name, code="INVALID_IMAGE") from exc
    return ContentFile(raw, name=uuid4().hex + "." + suffix)


def validate_uploads(document, files):
    images = document.get("images", {})
    require_keys(images, {"cover", "hero", "inline"}, "images.")
    remaining = dict(files)
    main = {}
    inline = []
    positions = set()

    def part(name, key):
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name)
            or name not in remaining
        ):
            raise Problem("Expected a distinct uploaded file part.", key)
        return _image(remaining.pop(name), name)

    for name, attribute in [("cover", "cover"), ("hero", "hero_image")]:
        if name in images:
            main[attribute] = part(images[name], "images." + name)
    rows = images.get("inline", [])
    if not isinstance(rows, list) or len(rows) > 12:
        raise Problem("Expected up to 12 inline images.", "images.inline")
    for number, row in enumerate(rows):
        prefix = f"images.inline.{number}."
        require_keys(row, {"position", "alt_text", "caption", "part"}, prefix)
        pos = positive(row.get("position"), prefix + "position", 32767)
        if pos in positions:
            raise Problem("Duplicate image position.", prefix + "position")
        positions.add(pos)
        inline.append(
            {
                "position": pos,
                "alt_text": text(row.get("alt_text", ""), prefix + "alt_text", 512),
                "caption": text(row.get("caption", ""), prefix + "caption", 2000),
                "image": part(row.get("part"), prefix + "part"),
            }
        )
    if remaining:
        raise Problem("Unexpected file part.", sorted(remaining)[0], status=400, code="INVALID_REQUEST")
    return Uploads(main, inline)
