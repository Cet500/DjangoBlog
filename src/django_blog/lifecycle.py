"""Shared publication state machine for native and existing Django models."""

from django.db import models, router
from django.utils import timezone

from .conf import configured
from .content import prepare
from .publication import display_datetime, show_updated_at
from .reading_time import article_minutes


class ArticleLifecycle(models.Model):
    """Keep local tables, user fields, media processing and routing intact.

    A subclass supplies rich_content, reading_time, toc_json, created_at, updated_at,
    is_published, publish_at, published_at and inline_images. Call super().save()
    after project-specific preprocessing.
    """

    class Meta:
        abstract = True

    @property
    def rich_content_html(self):
        renderer = configured("RENDERER")
        if renderer:
            return renderer(self)
        from .rendering import default_body

        return default_body(self, type(self).objects.published())

    @property
    def display_at(self):
        return display_datetime(self.published_at, self.created_at)

    @property
    def show_updated_at(self):
        return show_updated_at(self.created_at, self.updated_at)

    @property
    def is_scheduled(self):
        return self.publish_at is not None and not self.is_published

    def save(self, *args, **kwargs):
        fields = kwargs.get("update_fields")
        if fields is not None:
            fields = set(fields)
            if not fields:
                return
            kwargs["update_fields"] = fields
        if fields is None or "rich_content" in fields:
            self.rich_content, self.toc_json = prepare(self.rich_content)
            self.reading_time = article_minutes(self)
            if fields is not None:
                fields.update({"reading_time", "toc_json"})
        # An unrelated partial save must not overwrite a concurrent publication.
        publication = fields is None or fields.intersection({"publish_at", "is_published", "published_at"})
        bind_created = False
        if publication:
            if self.publish_at is not None:
                self.is_published = False
                if fields is not None:
                    fields.add("is_published")
            elif self.is_published and self.published_at is None:
                bind_created = self._state.adding
                if not bind_created:
                    self.published_at = timezone.now()
                    if fields is not None:
                        fields.add("published_at")
        super().save(*args, **kwargs)
        if bind_created:
            # created_at may be auto_now_add. Keep both timestamps identical.
            using = self._state.db or router.db_for_write(type(self), instance=self)
            type(self)._base_manager.using(using).filter(pk=self.pk, published_at__isnull=True).update(
                published_at=models.F("created_at")
            )
            self.refresh_from_db(fields=["published_at"], using=using)
