from django.core.management.base import BaseCommand

from django_blog.scheduler import timer


class Command(BaseCommand):
    help = "Publish due articles and report the number of records updated."

    def handle(self, *args, **options):
        published = timer.publish_due()
        timer.reset()
        self.stdout.write(str(len(published)))
