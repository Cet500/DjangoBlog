"""Site policies supply the role filters, fallback account and brand."""

from django.contrib.auth import get_user_model


def author_id(*priorities, **account):
    users = get_user_model().objects
    for criteria in (*priorities, {}):
        pk = users.filter(**criteria).order_by("id").values_list("id", flat=True).first()
        if pk is not None:
            return pk
    return users.create(is_active=True, **account).pk


def article_title(post, suffix, *, always_suffix=False):
    explicit = (post.seo_title or "").strip()
    if explicit and not always_suffix:
        return explicit
    return (explicit or post.title.strip()) + suffix


def article_keywords(post):
    return (post.seo_keywords or "").strip()
