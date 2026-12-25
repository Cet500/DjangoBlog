"""Recalculate the stored duration after inline formsets change."""

from django.db.models.signals import post_delete, post_save

from .reading_time import article_minutes


def watch_inline_images(image_model, parent_field):
    parent = image_model._meta.get_field(parent_field).related_model

    def refresh(sender, instance, using, raw=False, **kwargs):
        if raw:
            return
        pk = getattr(instance, parent_field + "_id")
        articles = parent.objects.using(using).filter(pk=pk)
        article = articles.only("id", "rich_content", "reading_time").first()
        if article is None:
            return
        minutes = article_minutes(article)
        if minutes != article.reading_time:
            articles.filter(rich_content=article.rich_content).update(reading_time=minutes)

    for signal in (post_save, post_delete):
        signal.connect(
            refresh, sender=image_model, weak=False, dispatch_uid=image_model._meta.label + ".reading_time"
        )
