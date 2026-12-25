from django.core.management.base import BaseCommand
from django.db import transaction

from django_blog.reading_time import article_minutes
from django_blog.registration import article_model


class Command(BaseCommand):
    help = "Check stored reading times. Pass --apply to update only the duration column."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        manager = article_model()._default_manager
        qs = manager.only("pk", "reading_time", "rich_content").order_by("pk")
        if hasattr(qs, "nocache"):
            qs = qs.nocache()
        reviewed = changed = 0
        # Page by primary key, keeping row locks brief and memory bounded.
        last = None
        while True:
            batch = qs if last is None else qs.filter(pk__gt=last)
            with transaction.atomic():
                records = list((batch.select_for_update() if options["apply"] else batch)[:100])
                if not records:
                    break
                for item in records:
                    reviewed += 1
                    minutes = article_minutes(item)
                    if minutes == item.reading_time:
                        continue
                    changed += 1
                    if options["apply"]:
                        update = manager.filter(pk=item.pk)
                        getattr(update, "invalidated_update", update.update)(reading_time=minutes)
                last = records[-1].pk
        action = "updated" if options["apply"] else "would update"
        self.stdout.write(f"Reviewed {reviewed}, {action} {changed}.")
