"""Stable ordering of public articles, independent of list filters."""

from django.db.models import Q

NEWEST = "-published_at"
OLDEST = "published_at"
POPULAR = "popular"


def ordered(posts, sort=NEWEST):
    if sort == OLDEST:
        return posts.order_by("published_at", "id")
    return posts.order_by("-published_at", "-id")


def neighbors(posts, article):
    date = article.published_at
    if not date:
        return None, None
    posts = posts.exclude(slug="")
    older = Q(published_at__lt=date) | Q(published_at=date, pk__lt=article.pk)
    newer = Q(published_at__gt=date) | Q(published_at=date, pk__gt=article.pk)
    return ordered(posts.filter(older)).first(), ordered(posts.filter(newer), OLDEST).first()


def list_sort(request):
    value = request.GET.get("sort", "").strip()
    return value if value in (OLDEST, POPULAR) else NEWEST


def by_popularity(posts, attach_counts):
    items = attach_counts(posts)
    items.sort(key=lambda post: (post.view_count, post.pk), reverse=True)
    return items
