from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from django_blog.chronology import neighbors
from django_blog.models import (
    Article,
    ArticleCategory,
    ArticleImage,
    Category,
    RelatedArticle,
)
from django_blog.scheduler import timer


class ModelsTest(TestCase):
    def setUp(self):
        timer.reset()
        self.addCleanup(timer.reset)
        self.author = get_user_model().objects.create_user("author", is_staff=True)

    def new(self, title="Example", **kw):
        return Article.objects.create(author=self.author, title=title, **kw)

    def test_created_dates_slug_and_sanitization(self):
        a = self.new(
            "Über das Haus",
            is_published=True,
            rich_content="<h1>One</h1><h2>One</h2><p onclick='x'>Test</p>",
        )
        self.assertEqual(a.slug, "über-das-haus")
        self.assertEqual(a.published_at, a.created_at)
        self.assertEqual([row["anchor"] for row in a.toc_json], ["one", "one-2"])
        self.assertNotIn("onclick", a.rich_content)
        a.rich_content = "<h3>New</h3>" + " text" * 170
        a.save(update_fields=["rich_content"])
        a.refresh_from_db()
        self.assertEqual(a.reading_time, 2)
        self.assertEqual(a.toc_json[0]["text"], "New")

    def test_admin_checks_generated_slug_before_insert(self):
        from django_blog.admin import ArticleForm

        self.new("Same title")
        for title in ("Same title!", "!!!"):
            form = ArticleForm({"title": title, "author": self.author.pk, "slug": ""})
            self.assertIn("slug", form.errors, title)

    def test_visibility(self):
        now = timezone.now()
        a = self.new("Public", is_published=True)
        b = self.new("Internal", is_internal=True)
        self.new("Hidden", is_internal=True, is_shown=False)
        self.new("Future", is_published=True, published_at=now + timedelta(days=1))
        self.new("Draft")
        self.assertSetEqual(set(Article.objects.visible_to(self.author)), {a, b})
        self.assertSetEqual(set(Article.objects.visible_to(AnonymousUser())), {a})

    def test_scheduler_and_stale_partial_save(self):
        moment = timezone.now() + timedelta(days=3)
        a = self.new(is_published=True, is_internal=True, publish_at=moment)
        self.assertFalse(a.is_published)
        self.assertEqual(timer.publish_due(), [])
        with patch("django.utils.timezone.now", return_value=moment):
            self.assertEqual(timer.publish_due(), [a.pk])
            self.assertEqual(timer.publish_due(), [])
        a.title = "Renamed"
        a.save(update_fields=["title"])
        a.refresh_from_db()
        self.assertTrue(a.is_published)
        self.assertIsNone(a.publish_at)
        self.assertFalse(a.is_internal)
        self.assertEqual(a.published_at, moment)

    def test_tied_dates(self):
        now = timezone.now()
        a, b, c = [self.new(str(n), is_published=True, published_at=now) for n in range(3)]
        self.assertEqual(neighbors(Article.objects.published(), b), (a, c))

    @override_settings(DJANGO_BLOG={"TOPIC_LIMIT": 2, "RELATED_LIMIT": 1})
    def test_editorial_limits_and_order(self):
        a, b, c = [self.new(str(n)) for n in range(3)]
        first, second, third = [Category.objects.create(title=str(i), slug=str(i)) for i in range(3)]
        a.set_categories([second, first])
        self.assertEqual(a.primary_category(), second)
        self.assertEqual(a.primary_category(selected=first), first)
        second.is_internal = True
        second.save()
        self.assertEqual(a.primary_category(), first)
        self.assertEqual(a.primary_category(user=self.author), second)
        for call in (
            lambda: a.categories.add(third),
            lambda: third.articles.add(a, b),
            lambda: ArticleCategory.objects.create(article=a, category=third),
        ):
            with self.assertRaises(ValidationError), transaction.atomic():
                call()
        self.assertEqual(b.categories.count(), 0)
        a.related.add(b)
        for call in (
            lambda: a.related.add(c),
            lambda: c.referenced_by.add(a),
            lambda: b.related.add(b),
            lambda: RelatedArticle.objects.create(article=a, target=c),
        ):
            with self.assertRaises(ValidationError), transaction.atomic():
                call()
        self.assertEqual(list(a.related.all()), [b])

    @override_settings(DJANGO_BLOG={"IMAGE_SECONDS": 40})
    def test_recalculate_after_media(self):
        a = self.new(rich_content="<p>[gallery 1 2]</p>")
        self.assertEqual(a.reading_time, 0)
        ArticleImage.objects.create(article=a, position=1, image="one.jpg")
        second = ArticleImage.objects.create(article=a, position=2, image="two.jpg")
        a.refresh_from_db()
        self.assertEqual(a.reading_time, 2)
        second.delete()
        a.refresh_from_db()
        self.assertEqual(a.reading_time, 0)
