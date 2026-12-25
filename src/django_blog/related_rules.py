"""Limits for directed links, including writes via the reverse manager."""

from django.core.exceptions import ValidationError
from django.db.models import Count
from django.db.models.signals import m2m_changed


def watch_related(model, field_name, limit, *, self_message, limit_message):
    field = model._meta.get_field(field_name)
    source = field.m2m_field_name() + "_id"

    def validate(sender, instance, action, reverse, pk_set, using, **kwargs):
        if action != "pre_add" or not pk_set:
            return
        maximum = limit() if callable(limit) else limit
        if instance.pk in pk_set:
            raise ValidationError(self_message)
        ids = pk_set if reverse else [instance.pk]
        list(
            model.objects.using(using)
            .select_for_update()
            .filter(pk__in=ids)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        links = sender.objects.using(using)
        if reverse:
            existing = links.filter(**{source + "__in": pk_set})
            over_limit = (
                existing.values(source).annotate(total=Count("pk")).filter(total__gte=maximum).exists()
            )
        else:
            count = links.filter(**{source: instance.pk}).count()
            over_limit = count + len(pk_set) > maximum
        if maximum <= 0 or over_limit:
            raise ValidationError(limit_message, params={"count": maximum})

    m2m_changed.connect(
        validate,
        sender=field.remote_field.through,
        weak=False,
        dispatch_uid=model._meta.label + ".related_limit",
    )
