"""Editorial topic limits, independent of free tags."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.db.models.signals import m2m_changed
from django.utils.translation import gettext_lazy as _

from .conf import topic_limit


def check_topic_count(count):
    if count > topic_limit():
        message = (
            "Можно выбрать не более %(limit)s рубрик."
            if settings.LANGUAGE_CODE.startswith("ru")
            else _("Select at most %(limit)s topics.")
        )
        raise ValidationError(message, params={"limit": topic_limit()})


def validate_topics(value):
    if value is not None:
        check_topic_count(value.count())
    return value


def watch_topics(article, name):
    field = article._meta.get_field(name)
    source = field.m2m_field_name() + "_id"

    def check(sender, instance, action, reverse, pk_set, using, **kwargs):
        if action != "pre_add" or not pk_set:
            return
        ids = pk_set if reverse else [instance.pk]
        # M2M managers run pre_add inside an atomic block.
        list(
            article.objects.using(using)
            .select_for_update()
            .filter(pk__in=ids)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        links = sender.objects.using(using).filter(**{source + "__in": ids})
        counts = links.values(source).annotate(total=Count("pk")).values_list("total", flat=True)
        check_topic_count(max(counts, default=0) + (1 if reverse else len(pk_set)))

    m2m_changed.connect(
        check, sender=field.remote_field.through, weak=False, dispatch_uid=article._meta.label + ".topics"
    )
