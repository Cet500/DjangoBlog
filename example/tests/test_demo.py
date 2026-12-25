from tempfile import TemporaryDirectory

from django.test import TestCase

from django_blog.models import Article
from example.seed import load


class DemoTests(TestCase):
    def test_seed_showcase_and_repeat(self):
        with TemporaryDirectory() as media, self.settings(MEDIA_ROOT=media):
            load()
            load()
            cases = {
                "first-light": ("<table>", "blog-stats__value"),
                "river-sketchbook": ('class="sketchbook"', "sketchbook.js", "<figcaption>"),
                "reed-bed": ("<ol>", "<blockquote>"),
                "under-the-arches": ("blog-faq__item", 'class="comment"'),
                "pencil-and-paper": ("<ul>", "Collection"),
            }
            self.assertEqual(Article.objects.count(), len(cases))
            for slug, fragments in cases.items():
                with self.subTest(slug=slug):
                    article = Article.objects.get(slug=slug)
                    self.assertTrue(article.cover.storage.exists(article.cover.name))
                    page = self.client.get(article.get_absolute_url())
                    for part in fragments:
                        self.assertContains(page, part)
                    if slug == "first-light":
                        self.assertNotContains(page, "blog-faq__item")
                    if slug == "river-sketchbook":
                        self.assertTemplateUsed(page, "django_blog/gallery.html")
                        self.assertEqual(article.tags.count(), 8)
                        self.assertEqual(article.inline_images.count(), 4)
                    if slug == "under-the-arches":
                        self.assertEqual(article.comments.count(), 2)
            walk = Article.objects.get(slug="first-light")
            walk.rich_content = "<p>My own route</p>"
            walk.save()
            load()
            walk.refresh_from_db()
            self.assertEqual(walk.rich_content, "<p>My own route</p>")
