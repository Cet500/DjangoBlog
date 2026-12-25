from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Import requires a separate settings module with the native DjangoBlog app."

    def handle(self, *args, **options):
        raise CommandError("Enable django_blog in the migration settings to import a legacy blog.")
