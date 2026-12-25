import json
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from django_blog.models import Article, Category, PublicationReceipt, Tag
from django_blog.scheduler import timer


class PublicationAPI(TestCase):
    def setUp(self):
        self.editor = get_user_model().objects.create_user(
            username="writer", is_staff=True, is_superuser=True
        )
        self.client.force_login(self.editor)
        self.cat = Category.objects.create(title="Walks", slug="walks")
        self.tag = Tag.objects.create(name="City", slug="city")
        self.url = reverse("django_blog_api:articles")
        self.data = {
            "title": "New entry",
            "html": "<h2>A walk</h2><p>First line</p>",
            "category_ids": [self.cat.pk],
            "tags": ["city"],
        }
        self.key = str(uuid4())

    def send(self, data=None, **kwargs):
        return self.client.post(
            self.url,
            self.data if data is None else data,
            content_type="application/json",
            headers={"Idempotency-Key": self.key},
            **kwargs,
        )

    def test_staff_permission_and_csrf(self):
        external = Client(enforce_csrf_checks=True)
        external.force_login(self.editor)
        self.assertEqual(external.post(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.editor.is_superuser = False
        self.editor.save()
        self.client.force_login(self.editor)
        self.assertEqual(self.send().status_code, 403)
        self.assertFalse(Article.objects.exists())

    def test_create_and_replay(self):
        result = self.send()
        self.assertEqual(result.status_code, 201, result.content)
        obj = Article.objects.get()
        self.assertEqual(result["Location"], obj.get_absolute_url())
        self.assertEqual(obj.author, self.editor)
        self.assertEqual(obj.tags.get(), self.tag)
        self.assertEqual(obj.primary_category(), self.cat)
        self.assertIn('id="a-walk"', obj.rich_content)
        replay = self.send()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(result.json(), replay.json())
        self.assertEqual(self.send({**self.data, "title": "Other"}).status_code, 409)
        self.assertEqual(Article.objects.count(), 1)

    def test_schedule_replays_original_status(self):
        deadline = timezone.now() + timedelta(days=1)
        self.data["publish_at"] = deadline.isoformat()
        result = self.send()
        self.assertEqual(result.status_code, 201, result.content)
        self.assertEqual(result.json()["status"], "scheduled")
        self.assertFalse(Article.objects.published().exists())
        Article.objects.update(publish_at=timezone.now() - timedelta(minutes=1))
        timer.publish_due()
        self.assertTrue(Article.objects.published().exists())
        self.assertEqual(self.send().json(), result.json())

    def test_directory_and_update(self):
        post = self.send().json()
        url = reverse("django_blog_api:article", args=[post["article_id"]])
        self.assertEqual(self.client.get(url).json()["tag_ids"], [self.tag.pk])
        self.assertEqual(
            self.client.get(self.url, {"limit": 1}).json()["items"][0]["title"], self.data["title"]
        )
        self.assertEqual(
            self.client.get(reverse("django_blog_api:categories")).json()["items"][0]["slug"], "walks"
        )
        response = self.client.patch(
            url, {"category_ids": [], "short_text": "Updated"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(Article.objects.get().categories.exists())
        self.assertEqual(Article.objects.get().short_text, "Updated")
        response = self.client.patch(
            url, {"related_articles": [post["slug"]]}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 422)

    def test_malformed_packages_write_nothing(self):
        for changes in (
            {"publish_at": "2020-01-01T10:00:00Z"},
            {"publish_at": "2020-01-01T10:00:00"},
            {"category_ids": [True]},
            {"category_ids": [2**64]},
            {"categories": ["walks"]},
            {"html": "[product unregistered.model 3]"},
            {"html": "[gallery 1 4]"},
            {"tags": ["unlisted"]},
            {"unknown": "flag"},
            {"html": "[blog 987]"},
            {"related_articles": ["none"]},
            {"title": None},
            {"html": "[faq][a]oops[/a][/faq]"},
        ):
            with self.subTest(data=changes):
                self.assertEqual(self.send({**self.data, **changes}).status_code, 422)
        self.assertEqual(self.send('{"title":"duplicate","title":"other"}').status_code, 400)
        self.assertFalse(Article.objects.exists())
        self.assertFalse(PublicationReceipt.objects.exists())

    def test_inline_upload_and_fingerprint(self):
        def form(colour):
            raw = BytesIO()
            Image.new("RGB", (2, 2), colour).save(raw, format="PNG")
            return {
                "article": json.dumps(
                    {
                        **self.data,
                        "html": "<p>[image 1]</p>",
                        "images": {"inline": [{"position": 1, "part": "a", "alt_text": "View"}]},
                    }
                ),
                "a": SimpleUploadedFile("upload.png", raw.getvalue(), content_type="image/png"),
            }

        with TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            headers = {"Idempotency-Key": self.key}
            response = self.client.post(self.url, form("green"), headers=headers)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertEqual(Article.objects.get().inline_images.get().alt_text, "View")
            self.assertEqual(self.client.post(self.url, form("red"), headers=headers).status_code, 409)
            self.assertEqual(len(list(Path(root).rglob("*.png"))), 1)

    def test_machine_auth_replaces_session(self):
        def check(token, permission):
            if token == "demo" and permission == "django_blog.view_article":
                return self.editor

        with override_settings(DJANGO_BLOG={"API_AUTHENTICATE": check}):
            self.assertEqual(self.client.get(self.url).status_code, 401)
            self.assertEqual(
                self.client.get(self.url, headers={"Authorization": "Bearer demo"}).status_code, 200
            )
            self.assertEqual(
                self.client.post(self.url, headers={"Authorization": "Bearer demo"}).status_code, 401
            )

    def test_bad_image_and_storage_cleanup_on_rollback(self):
        from unittest.mock import patch

        from django.db import IntegrityError

        def upload(raw):
            return self.client.post(
                self.url,
                {
                    "article": json.dumps({**self.data, "images": {"cover": "cover"}}),
                    "cover": SimpleUploadedFile("cover.jpg", raw, content_type="image/jpeg"),
                },
                headers={"Idempotency-Key": self.key},
            )

        with TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            self.assertEqual(upload(b"not an image").status_code, 422)
            data = BytesIO()
            Image.new("RGB", (4, 3), "green").save(data, format="JPEG")
            with patch.object(Article, "save", side_effect=IntegrityError):
                self.assertEqual(upload(data.getvalue()).status_code, 409)
            self.assertFalse(Article.objects.exists())
            self.assertFalse(PublicationReceipt.objects.exists())
            self.assertFalse(any(f.is_file() for f in Path(root).rglob("*")))

    def test_replay_accepts_equivalent_offset_and_stale_deadline(self):
        from datetime import timezone as tz
        from unittest.mock import patch

        deadline = timezone.now() + timedelta(days=1)
        result = self.send({**self.data, "publish_at": deadline.isoformat()})
        local = deadline.astimezone(tz(timedelta(hours=3))).isoformat()
        with patch("django_blog.api.service.timezone.now", return_value=deadline + timedelta(days=1)):
            replay = self.send({**self.data, "publish_at": local})
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), result.json())

    def test_directory_filter_pagination_and_related(self):
        first = self.send().json()
        self.key = str(uuid4())
        other = self.send({**self.data, "title": "Other", "related_articles": [first["slug"]]}).json()
        detail = self.client.get(reverse("django_blog_api:article", args=[other["article_id"]]))
        self.assertEqual(detail.json()["related_articles"], [first["slug"]])
        page = self.client.get(self.url, {"limit": 1}).json()
        self.assertEqual(page["next_after_id"], first["article_id"])
        page = self.client.get(self.url, {"limit": 1, "after_id": page["next_after_id"]}).json()
        self.assertEqual(page["items"][0]["article_id"], other["article_id"])
        self.assertIsNone(page["next_after_id"])
        self.assertEqual(self.client.get(self.url, {"limit": 101}).status_code, 422)
        self.assertEqual(self.client.get(reverse("django_blog_api:article", args=[2**64])).status_code, 404)
