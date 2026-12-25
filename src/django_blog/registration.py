"""Bind publication services to the native model or a configured host model."""

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models.signals import post_delete, post_save

from .conf import configured, option, related_limit
from .reading_updates import watch_inline_images
from .related_rules import watch_related
from .topics import watch_topics


def article_model():
    if apps.is_installed("django_blog"):
        return apps.get_model("django_blog.Article")
    label = option("ARTICLE_MODEL")
    if not label:
        raise ImproperlyConfigured("Set DJANGO_BLOG['ARTICLE_MODEL'] to the host app.Model label.")
    return apps.get_model(label)


def publication_timer():
    if apps.is_installed("django_blog"):
        from .scheduler import timer

        return timer
    timer = configured("TIMER")
    if timer is None:
        raise ImproperlyConfigured("Set DJANGO_BLOG['TIMER'] to the host publication timer.")
    return timer


def reset_after_change(sender, using, **kwargs):
    transaction.on_commit(publication_timer().reset, using=using)


def register_article(*, native=False):
    if not native and not option("ARTICLE_MODEL"):
        # Hosts can also use only the static files and individual Python functions.
        return
    model = article_model()
    topic_field = "categories" if native else option("TOPIC_FIELD", "categories")
    related_field = "related" if native else option("RELATED_FIELD", "related")
    if topic_field:
        watch_topics(model, topic_field)
    if related_field:
        watch_related(
            model,
            related_field,
            related_limit,
            self_message=option("SELF_LINK_ERROR", "An article cannot link to itself."),
            limit_message=option("RELATED_LIMIT_ERROR", "Select at most %(count)s related articles."),
        )
    relation = model._meta.get_field("inline_images")
    watch_inline_images(relation.related_model, relation.field.name)
    if native or option("TIMER"):
        for signal in (post_save, post_delete):
            signal.connect(reset_after_change, sender=model, dispatch_uid="django_blog.reset_timer")
