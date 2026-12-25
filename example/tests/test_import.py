from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from django_blog.importing import CopyError, Source, _snapshot, copy_blog
from django_blog.models import Article, ArticleImage, Category, Comment, Tag


class VerifiedCopy(TestCase):
    def setUp(self):
        writer = get_user_model().objects.create_user(username="writer")
        self.first = Article.objects.create(pk=51, title="First", author=writer, is_published=True)
        self.last = Article.objects.create(
            pk=75,
            title="Second",
            author=writer,
            cover="files/a.webp",
            rich_content="<p>[blog 51]</p>",
            publish_at=timezone.now() + timedelta(days=2),
        )
        self.last.related.add(self.first)
        first = Category.objects.create(slug="first", title="First")
        second = Category.objects.create(slug="second", title="Second", is_internal=True)
        self.last.set_categories([second, first])
        self.last.tags.add(Tag.objects.create(name="Label", slug="label"))
        ArticleImage.objects.create(article=self.last, position=3, image="files/b.jpg", alt_text="Scene")
        Comment.objects.create(article=self.last, user=writer, content="Review me")
        self.source = Source(
            articles=Article.objects.all(),
            categories=Category.objects.all(),
            comments=Comment.objects.all(),
        )

    def test_roundtrip(self):
        # Use the same tables as a stand-in for a host, then replay the source snapshot.
        rows = _snapshot(self.source)
        with patch("django_blog.importing._snapshot", return_value=rows):
            with self.assertRaises(CopyError):
                copy_blog(self.source, apply=True)
            Article.objects.all().delete()
            Category.objects.all().delete()
            Tag.objects.all().delete()
            dry = copy_blog(self.source)
            self.assertFalse(Article.objects.exists())
            committed = copy_blog(self.source, apply=True)
            self.assertEqual(dry, committed)
            self.assertEqual(committed, copy_blog(self.source, verify_only=True))
            post = Article.objects.get(pk=self.last.pk)
            self.assertEqual(post.created_at, self.last.created_at)
            self.assertEqual(post.updated_at, self.last.updated_at)
            self.assertEqual(post.publish_at, self.last.publish_at)
            self.assertEqual(post.cover.name, "files/a.webp")
            self.assertEqual(post.category_links.first().category.slug, "second")
            self.assertEqual(post.tags.get().name, "Label")
            self.assertEqual(post.related.get().pk, self.first.pk)
            self.assertEqual(post.inline_images.get().position, 3)
            self.assertTrue(post.comments.get().is_hidden)
            Article.objects.filter(pk=self.first.pk).update(title="Modified")
            with self.assertRaises(CopyError):
                copy_blog(self.source, verify_only=True)

    def test_dangling_link_refuses_copy(self):
        source = Source(
            articles=Article.objects.exclude(pk=self.first.pk), categories=Category.objects.all()
        )
        with self.assertRaisesMessage(CopyError, "outside the import"):
            _snapshot(source)

    def test_error_rolls_back_whole_batch(self):
        rows = _snapshot(self.source)
        Article.objects.all().delete()
        Category.objects.all().delete()
        Tag.objects.all().delete()
        rows[Article][0]["title"] = "Second"
        from django.db import IntegrityError

        with patch("django_blog.importing._snapshot", return_value=rows), self.assertRaises(IntegrityError):
            copy_blog(self.source, apply=True)
        self.assertFalse(Category.objects.exists())
        self.assertFalse(Tag.objects.exists())
