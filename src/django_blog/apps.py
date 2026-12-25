from django.apps import AppConfig


class BlogConfig(AppConfig):
    name = "django_blog"
    verbose_name = "Blog"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import checks  # noqa: F401
        from .registration import register_article

        register_article(native=True)
