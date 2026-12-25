from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import override

from django_blog.editor.media import editor_files


class EditorIntegrationTests(TestCase):
    def setUp(self):
        self.editor = get_user_model().objects.create_superuser(username="admin")
        self.client.force_login(self.editor)

    def test_both_languages_load_admin_styles_once_before_host_styles(self):
        for language in ("ru", "en"):
            with self.subTest(language=language):
                css, _ = editor_files(language, styles=("django_blog/editor_admin.css", "host.css"))
                self.assertEqual(
                    css["all"],
                    ("assets/sceditor/themes/square.min.css", "django_blog/editor_admin.css", "host.css"),
                )
                default, _ = editor_files(language)
                self.assertEqual(default["all"].count("django_blog/editor_admin.css"), 1)

    def test_assets_and_localization(self):
        css, js = editor_files("ru", init="local.js", scripts=("price.js",))
        self.assertEqual(js[-2:], ("local.js", "price.js"))
        for path in [
            *css["all"],
            *js[:-2],
            "assets/sceditor/themes/content/default.min.css",
            "assets/sceditor/LICENSE.md",
        ]:
            matches = finders.find(path, find_all=True)
            self.assertEqual(len(matches), 1, path)
            self.assertTrue(Path(matches[0]).is_file())
        with override("ru"):
            response = self.client.get(reverse("admin:django_blog_article_add"))
        self.assertContains(response, "sceditor.min.js")
        self.assertContains(response, "languages/ru.min.js")
        self.assertContains(response, "editor_admin.css", count=1)
        self.assertContains(response, "data-product-url")
        response = self.client.get(reverse("admin:django_blog_article_changelist"))
        self.assertNotContains(response, "sceditor.min.js")

    def test_picker_obeys_visibility_and_order(self):
        from django_blog.models import Category

        hidden = Category.objects.create(title="Secret", slug="closed", is_internal=True)
        visible = Category.objects.create(title="Walks", slug="walks")
        url = reverse("admin:article_products")
        model = "django_blog.category"
        self.assertEqual(
            self.client.get(url, {"model": model}).json()["items"],
            [{"id": str(visible.pk), "title": "Walks"}],
        )
        result = self.client.get(
            url, {"card": [f"{model} {item.pk}" for item in [visible, hidden, visible]]}
        )
        cards = result.json()["cards"]
        self.assertIn("Walks", cards[0])
        self.assertEqual(cards[0], cards[2])
        self.assertEqual(cards[1], "")
