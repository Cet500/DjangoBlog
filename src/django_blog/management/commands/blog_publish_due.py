from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from django_blog.registration import publication_timer


class Command(BaseCommand):
    help = "Publish due articles and report the number of records updated."

    def handle(self, *args, **options):
        try:
            timer = publication_timer()
            published = timer.publish_due()
            timer.reset()
        except (DatabaseError, ImproperlyConfigured) as exc:
            raise CommandError("Could not publish due articles.") from exc
        self.stdout.write(str(len(published)))
