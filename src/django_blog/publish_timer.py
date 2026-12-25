"""First request after the deadline publishes each pending article once."""

import logging
import threading
import time

from django.db import DatabaseError
from django.utils import timezone

logger = logging.getLogger(__name__)


class PublishTimer:
    def __init__(self, model, after_publish, *, fresh=None, refresh_seconds=60):
        self.model = model
        self.after_publish = after_publish
        self.fresh = fresh
        self.refresh_seconds = refresh_seconds
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.refresh_at = 0.0
        self.due_at = None

    def pending(self):
        qs = self.model.objects.filter(is_published=False, publish_at__isnull=False)
        return self.fresh(qs) if self.fresh else qs

    def next_due_at(self):
        return self.pending().order_by("publish_at").values_list("publish_at", flat=True).first()

    def publish_due(self, *, request=None):
        due = self.pending().filter(publish_at__lte=timezone.now()).values_list("pk", "publish_at")
        published = []
        for pk, deadline in due:
            # Another process can publish or reschedule the article after our read.
            qs = self.model.objects.filter(pk=pk, is_published=False, publish_at=deadline)
            update = getattr(qs, "invalidated_update", qs.update)
            if update(is_internal=False, is_published=True, published_at=deadline, publish_at=None):
                published.append(pk)
                self.after_publish(pk, deadline, request=request)
        return published

    def _refresh(self):
        self.due_at = self.next_due_at()
        self.refresh_at = time.monotonic() + self.refresh_seconds

    def maybe_publish_due(self, *, request=None):
        if time.monotonic() < self.refresh_at and (self.due_at is None or timezone.now() < self.due_at):
            return
        if not self.lock.acquire(blocking=False):
            return
        try:
            if time.monotonic() >= self.refresh_at:
                self._refresh()
            if self.due_at is not None and timezone.now() >= self.due_at:
                self.publish_due(request=request)
                self._refresh()
        except DatabaseError:
            logger.exception("Scheduled publication failed for %s", self.model._meta.label)
            self.due_at = None
            self.refresh_at = time.monotonic() + self.refresh_seconds
        finally:
            self.lock.release()
