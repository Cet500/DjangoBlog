"""Database and media side effects for the optional native publication API."""

import logging
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from django_blog.authoring import validate_body
from django_blog.conf import option, related_limit, topic_limit
from django_blog.content import prepare
from django_blog.content.blog_embed import collect_blog_embed_ids
from django_blog.content.pipeline import protect_attributes
from django_blog.contracts import (
    UnknownSlug,
    format_utc,
    parse_publish_at,
    publication_fields,
    publication_response,
    resolve_slugs,
)
from django_blog.models import (
    Article,
    ArticleImage,
    Category,
    PublicationReceipt,
    RelatedArticle,
    Tag,
)
from django_blog.visibility import public_filter

from .inputs import Problem, fingerprint, require_keys, sequence, text, validate_uploads

logger = logging.getLogger(__name__)
EDITABLE = {
    "title",
    "html",
    "short_text",
    "seo",
    "publish_at",
    "related_articles",
    "categories",
    "category_ids",
    "tags",
    "tag_ids",
}


def directory():
    return Article.objects.filter(
        public_filter() | Q(is_shown=True, is_published=False, publish_at__isnull=False)
    )


def describe(article, *, detail=False):
    data = publication_response(article, article.publish_at)
    data.update(
        title=article.title,
        publication_at=format_utc(article.published_at) if article.published_at else None,
    )
    if detail:
        data.update(
            short_text=article.short_text,
            html=article.rich_content,
            seo={
                "title": article.seo_title,
                "description": article.seo_description,
                "keywords": article.seo_keywords,
            },
            category_ids=list(article.visible_categories().values_list("pk", flat=True)),
            tag_ids=list(article.tags.order_by("pk").values_list("pk", flat=True)),
            related_articles=list(
                article.related.published()
                .order_by("incoming_links__position", "pk")
                .values_list("slug", flat=True)
            ),
        )
    return data


def _selection(doc, queryset, name, id_name, limit):
    if name in doc and id_name in doc:
        raise Problem(f"Choose either {name} or {id_name}.", id_name)
    if name in doc:
        try:
            return resolve_slugs(queryset, sequence(doc, name, limit))
        except UnknownSlug as exc:
            raise Problem("Unknown slug.", name) from exc
    if id_name in doc:
        ids = sequence(doc, id_name, limit, ids=True)
        objects = queryset.in_bulk(ids)
        if len(objects) != len(ids):
            raise Problem("Unknown ID.", id_name)
        return [objects[pk] for pk in ids]
    return None


def _prepare(article, doc, *, creating, positions):
    require_keys(doc, EDITABLE | ({"images"} if creating else set()))
    if not doc:
        raise Problem("Empty document.")
    if creating or "title" in doc:
        article.title = text(doc.get("title"), "title", 255, required=True)
        if creating:
            article.slug = slugify(article.title, allow_unicode=True)[:255]
            if not article.slug:
                raise Problem("Title needs a letter or digit.", "title")
    if "short_text" in doc:
        article.short_text = text(doc["short_text"], "short_text", 2000)
    if "seo" in doc:
        seo = doc["seo"]
        require_keys(seo, {"title", "description", "keywords"}, "seo.")
        for key in seo:
            setattr(article, "seo_" + key, text(seo[key], "seo." + key, 255 if key == "title" else 2000))
    if creating or "publish_at" in doc:
        deadline = parse_publish_at(doc.get("publish_at"))
        if deadline and deadline <= timezone.now():
            raise Problem("Publication time must be in the future.", "publish_at")
        for key, value in publication_fields(deadline, published_at=article.published_at).items():
            setattr(article, key, value)
    if creating or "html" in doc:
        raw = text(doc.get("html"), "html", 200000, required=True)
        try:
            validate_body(raw, positions=positions)
        except ValidationError as exc:
            raise Problem(exc.messages[0], "html") from exc
        body, _ = prepare(raw)
        if not body.strip():
            raise Problem("Article is empty.", "html")
        ids = collect_blog_embed_ids(
            protect_attributes(body), source_pk=None, max_embeds=option("ARTICLE_LIMIT", 3)
        )
        if ids and (
            article.pk in ids or Article.objects.published().filter(pk__in=ids).count() != len(ids)
        ):
            raise Problem("Unknown or unavailable article card.", "html")
        article.rich_content = body
    categories = _selection(doc, Category.visible_to(None), "categories", "category_ids", topic_limit())
    tags = _selection(doc, Tag.objects.all(), "tags", "tag_ids", 100)
    related = None
    if "related_articles" in doc:
        items = sequence(doc, "related_articles", related_limit())
        try:
            related = resolve_slugs(Article.objects.published().exclude(pk=article.pk), items)
        except UnknownSlug as exc:
            raise Problem("Unknown related article.", "related_articles") from exc
    return categories, tags, related


def _write(article, relations):
    categories, tags, related = relations
    article.save()
    if categories is not None:
        article.set_categories(categories)
    if tags is not None:
        article.tags.set(tags)
    if related is not None:
        article.outgoing_links.all().delete()
        RelatedArticle.objects.bulk_create(
            [
                RelatedArticle(article=article, target=target, position=pos)
                for pos, target in enumerate(related)
            ]
        )


def _stage(obj, attribute, upload, stored):
    file = getattr(obj, attribute)
    file.save(upload.name, upload, save=False)
    stored.append((file.storage, file.name))


def _create(actor, key, doc, files, stored):
    signature = fingerprint(doc, files)
    receipt, created = PublicationReceipt.objects.select_for_update().get_or_create(
        actor=actor, key=key, defaults={"fingerprint": signature}
    )
    if not created:
        if signature != receipt.fingerprint:
            raise Problem("Key used for another package.", status=409, code="IDEMPOTENCY_CONFLICT")
        return receipt.response, 200
    uploads = validate_uploads(doc, files)
    article = Article(author=actor)
    relations = _prepare(article, doc, creating=True, positions={row["position"] for row in uploads.inline})
    for attr, upload in uploads.main.items():
        _stage(article, attr, upload, stored)
    _write(article, relations)
    for row in uploads.inline:
        image = ArticleImage(
            article=article, **{key: value for key, value in row.items() if key != "image"}
        )
        _stage(image, "image", row["image"], stored)
        image.save()
    receipt.response = publication_response(article, article.publish_at)
    receipt.save(update_fields=["response"])
    return receipt.response, 201


def create(actor, raw_key, doc, files):
    try:
        key = UUID(raw_key or "")
        if key.version != 4 or str(key) != raw_key:
            raise ValueError
    except ValueError as exc:
        raise Problem("Idempotency-Key must be a UUIDv4.", status=400, code="INVALID_REQUEST") from exc
    stored = []
    try:
        with transaction.atomic():
            return _create(actor, key, doc, files, stored)
    except Exception as exc:
        for storage, name in stored:
            try:
                storage.delete(name)
            except Exception:
                logger.exception("Could not remove a staged article upload")
        if isinstance(exc, IntegrityError):
            raise Problem(
                "Duplicate or incompatible article.", status=409, code="ARTICLE_CONFLICT"
            ) from exc
        raise


def get_article(pk, *, lock=False):
    qs = directory()
    if lock:
        qs = qs.select_for_update()
    article = qs.filter(pk=pk).first() if 0 < pk < 2**63 else None
    if article is None:
        raise Problem("Article not found.", status=404, code="NOT_FOUND")
    return article


@transaction.atomic
def update(pk, doc):
    article = get_article(pk, lock=True)
    relations = _prepare(
        article,
        doc,
        creating=False,
        positions=set(article.inline_images.values_list("position", flat=True)),
    )
    try:
        _write(article, relations)
    except IntegrityError as exc:
        raise Problem("Duplicate or incompatible article.", status=409, code="ARTICLE_CONFLICT") from exc
    return describe(article, detail=True)
