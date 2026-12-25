from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save


class BlogConfig(AppConfig):
    name = "django_blog"
    verbose_name = "Blog"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import checks  # noqa: F401
        from .models import Article, ArticleImage
        from .reading_updates import watch_inline_images
        from .related_rules import watch_related
        from .scheduler import reset_after_change
        from .topics import watch_topics

        watch_topics(Article, "categories")
        watch_inline_images(ArticleImage, "article")
        from .conf import related_limit

        watch_related(
            Article,
            "related",
            related_limit,
            self_message="An article cannot link to itself.",
            limit_message="Select at most %(count)s related articles.",
        )
        for signal in (post_save, post_delete):
            signal.connect(reset_after_change, sender=Article, dispatch_uid="django_blog.reset_timer")
