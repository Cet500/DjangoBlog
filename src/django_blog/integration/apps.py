from pathlib import Path

from django.apps import AppConfig


class IntegrationConfig(AppConfig):
    def ready(self):
        from django_blog import checks  # noqa: F401
        from django_blog.registration import register_article

        register_article()

    name = "django_blog.integration"
    label = "django_blog_integration"
    verbose_name = "Blog integration"
    # Both installation modes use the same static and template directories.
    path = str(Path(__file__).resolve().parents[1])
