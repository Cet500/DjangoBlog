from django.db import transaction
from django.dispatch import Signal

from .models import Article
from .publish_timer import PublishTimer

article_published = Signal()


def notify(pk, deadline, *, request):
    transaction.on_commit(
        lambda: article_published.send_robust(sender=Article, pk=pk, published_at=deadline, request=request)
    )


timer = PublishTimer(Article, notify)


def reset_after_change(sender, using, **kwargs):
    transaction.on_commit(timer.reset, using=using)
