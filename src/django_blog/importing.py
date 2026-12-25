"""One-off, verified copy from an installed legacy Django app on the same database.

The host owns the mapping. Only explicit blog fields enter the target. Source rows
and files are never modified, and rendering or image processing is not invoked.
"""

import json
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from hashlib import sha256

from django.core.management.color import no_style
from django.db import connection, models, transaction
from django.utils import timezone

from .conf import related_limit, topic_limit
from .models import (
    Article,
    ArticleCategory,
    ArticleImage,
    Category,
    Comment,
    RelatedArticle,
    Tag,
)
from .scheduler import timer

type Fields = Mapping[str, str | Callable]


class CopyError(ValueError):
    """Stop instead of silently dropping a record, a link or an existing target."""


@dataclass(frozen=True)
class Source:
    articles: models.QuerySet
    categories: models.QuerySet
    comments: models.QuerySet | None = None
    article_fields: Fields = field(default_factory=dict)
    category_fields: Fields = field(default_factory=dict)
    category_field: str = "categories"
    tag_field: str = "tags"
    related_field: str = "related"
    primary_field: str | None = None
    comment_field: str = "article_id"


def _row(source, model, fields, aliases, defaults=None):
    """Map named fields, treating a missing optional field differently from a typo."""
    defaults = defaults or {}
    result = {"id": source.pk}
    for key in fields.split():
        name = aliases.get(key, key)
        if callable(name):
            value = name(source)
        elif key in defaults and key not in aliases:
            value = getattr(source, name, defaults[key])
        else:
            value = getattr(source, name)
        if value is None and key in defaults:
            value = defaults[key]
        target = model._meta.get_field(key)
        if isinstance(target, (models.CharField, models.TextField, models.FileField)):
            value = str(value or "")
            if target.max_length and len(value) > target.max_length:
                raise CopyError(
                    f"{model.__name__} {source.pk}: {key} exceeds {target.max_length} characters."
                )
        result[key] = value
    if set(aliases) - set(result):
        raise CopyError(f"Unknown field mapping for {model.__name__}.")
    if "slug" in result and not result["slug"]:
        raise CopyError(f"{model.__name__} {source.pk} needs a nonempty slug.")
    return result


def _pairs(source, name):
    """Preserve insertion order for plain M2M and explicit positions when available."""
    relation = source.articles.model._meta.get_field(name)
    through = relation.remote_field.through
    order = ["position", "pk"] if any(f.name == "position" for f in through._meta.fields) else ["pk"]
    rows = through._base_manager.order_by(*order).values_list(
        relation.m2m_field_name() + "_id", relation.m2m_reverse_field_name() + "_id"
    )
    pairs = defaultdict(list)
    for pk, target in rows:
        pairs[pk].append(target)
    return pairs


def _targets(pk, pairs, allowed, limit, primary=None):
    ids = pairs.get(pk, [])
    if len(ids) > limit or len(set(ids)) != len(ids):
        raise CopyError(f"Article {pk}: too many or duplicate links.")
    if not set(ids) <= allowed or (primary is not None and primary not in ids):
        raise CopyError(f"Article {pk}: link outside the import or missing primary category.")
    if primary is not None:
        return [primary] + [key for key in ids if key != primary]
    return ids


def _snapshot(source):
    for query in (source.articles, source.categories, source.comments):
        if query is not None and query.db != "default":
            raise CopyError("Import requires a shared default database.")
    categories = [
        _row(
            item,
            Category,
            "title slug description is_active is_internal",
            source.category_fields,
            {"description": "", "is_active": True, "is_internal": False},
        )
        for item in source.categories.order_by("pk")
    ]
    article_rows = []
    images, tag_links, category_links, related_links = [], [], [], []
    tags = {}
    category_ids = {item["id"] for item in categories}
    articles = list(source.articles.order_by("pk").prefetch_related(source.tag_field, "inline_images"))
    ids = {item.pk for item in articles}
    groups = _pairs(source, source.category_field)
    related = _pairs(source, source.related_field)
    for item in articles:
        pk = item.pk
        row = _row(
            item,
            Article,
            "author_id title slug short_text rich_content toc_json reading_time cover hero_image "
            "seo_title seo_description seo_keywords seo_og_image is_shown is_internal is_published "
            "publish_at published_at created_at updated_at",
            source.article_fields,
            {
                "hero_image": "",
                "seo_title": "",
                "seo_description": "",
                "seo_keywords": "",
                "seo_og_image": "",
                "short_text": "",
                "rich_content": "",
                "toc_json": [],
                "reading_time": 0,
                "is_internal": False,
            },
        )
        if row["author_id"] is None or row["is_published"] and row["publish_at"] is not None:
            raise CopyError(f"Article {pk}: missing author or ambiguous publication state.")
        article_rows.append(row)
        primary = getattr(item, source.primary_field) if source.primary_field else None
        for position, category in enumerate(_targets(pk, groups, category_ids, topic_limit(), primary)):
            category_links.append(dict(article_id=pk, category_id=category, position=position))
        for position, target in enumerate(_targets(pk, related, ids, related_limit())):
            if pk == target:
                raise CopyError(f"Article {pk} links to itself.")
            related_links.append(dict(article_id=pk, target_id=target, position=position))
        for tag in getattr(item, source.tag_field).all():
            tags[tag.pk] = _row(tag, Tag, "name slug", {})
            tag_links.append(dict(article_id=pk, tag_id=tag.pk))
        for image in item.inline_images.all():
            image_row = _row(
                image, ArticleImage, "position image alt_text caption", {}, {"alt_text": "", "caption": ""}
            )
            images.append(dict(article_id=pk, **image_row))
    comments = []
    if source.comments is not None:
        for comment in source.comments.order_by("pk"):
            row = _row(
                comment,
                Comment,
                "article_id user_id name content is_hidden created_at updated_at",
                {"article_id": source.comment_field},
                {"name": ""},
            )
            if row["article_id"] not in ids:
                raise CopyError(f"Comment {comment.pk} points outside the import.")
            comments.append(row)
    return {
        Category: categories,
        Tag: list(tags.values()),
        Article: article_rows,
        ArticleImage: images,
        ArticleCategory: category_links,
        Article.tags.through: tag_links,
        RelatedArticle: related_links,
        Comment: comments,
    }


def _write(model, rows):
    objects = [model(**record) for record in rows]
    model.objects.bulk_create(objects, batch_size=200)
    if model in (Article, Comment):
        # auto_now(_add) also runs on bulk_create. Restore source times before verification.
        for obj, row in zip(objects, rows, strict=True):
            obj.created_at, obj.updated_at = row["created_at"], row["updated_at"]
        model.objects.bulk_update(objects, ["created_at", "updated_at"], batch_size=200)


def _digest(rows):
    def canonical(value):
        if hasattr(value, "tzinfo") and timezone.is_aware(value):
            from datetime import UTC

            return value.astimezone(UTC).isoformat()
        return str(value)

    hashed = sha256()
    for line in sorted(
        json.dumps(row, ensure_ascii=False, sort_keys=True, default=canonical) for row in rows
    ):
        hashed.update(line.encode("utf-8") + b"\n")
    return hashed.hexdigest()


@transaction.atomic
def copy_blog(source, *, apply=False, verify_only=False):
    """Default to a transactional rehearsal. Never merge into populated tables."""
    if apply and verify_only:
        raise CopyError("Choose either apply or verify.")
    expected = _snapshot(source)
    if not verify_only:
        for model in expected:
            if model.objects.exists():
                raise CopyError(f"{model._meta.label} is not empty. Refusing to overwrite existing data.")
        for model, rows in expected.items():
            if rows:
                _write(model, rows)
    summary = {}
    for model, rows in expected.items():
        fields = list(rows[0]) if rows else ["pk"]
        actual = model.objects.values(*fields)
        digest = _digest(rows)
        if digest != _digest(actual):
            raise CopyError(f"{model._meta.label} failed verification.")
        summary[model._meta.model_name] = {"rows": len(rows), "sha256": digest}
    if apply:
        with connection.cursor() as cursor:
            for sql in connection.ops.sequence_reset_sql(no_style(), list(expected)):
                cursor.execute(sql)
        transaction.on_commit(timer.reset)
    elif not verify_only:
        transaction.set_rollback(True)
    return summary
