"""A single visibility rule shared by detail, listing, RSS and embed queries."""

from django.db import models
from django.utils import timezone


def public_filter(now=None):
    return models.Q(
        is_shown=True,
        is_internal=False,
        is_published=True,
        published_at__isnull=False,
        published_at__lte=now if now is not None else timezone.now(),
    )


def visible_filter(*, staff, now=None):
    visible = public_filter(now)
    if staff:
        visible |= models.Q(is_shown=True, is_internal=True)
    return visible


def can_view_internal(user):
    return bool(user and user.is_active and user.is_staff)


class ArticleQuerySet(models.QuerySet):
    staff_policy = staticmethod(can_view_internal)

    def published(self):
        return self.filter(public_filter())

    def visible_to(self, user):
        return self.filter(visible_filter(staff=self.staff_policy(user)))
