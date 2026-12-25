from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from django_blog.models import Article, ArticleImage, Category, Comment, Tag


class Readers(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="writer", is_staff=True)
        cls.field = Category.objects.create(slug="field", title="Field")
        cls.city = Category.objects.create(slug="city", title="City")
        cls.notes = Tag.objects.create(slug="notes", name="Notebook")
        cls.staff = Category.objects.create(slug="staff", title="Staff only", is_internal=True)
        cls.off = Category.objects.create(slug="gone", title="Offline", is_active=False)

        def post(title, **kwargs):
            return Article.objects.create(
                author=cls.user, title=title, is_published=kwargs.pop("public", True), **kwargs
            )

        cls.first = post("First")
        cls.private = post("Private", is_internal=True)
        cls.secret = post("Secret", public=False)
        cls.hidden = post("Hidden", is_shown=False)
        cls.future = post("Future", published_at=timezone.now() + timedelta(days=1))
        cls.last = post(
            "Утро",
            rich_content=(
                "<h2>A path</h2><p>[blog %d]</p>[blog %d][blog %d]"
                "[faq][q]Where?[/q][a]Here[/a][/faq]"
                "[stats][stat 12]Stops[/stat][/stats]"
                "<p>[gallery 1 4]</p><p>[image 1]</p>"
            )
            % (cls.first.pk, cls.private.pk, cls.secret.pk),
        )
        cls.last.set_categories([cls.field, cls.city, cls.staff, cls.off])
        cls.last.tags.add(cls.notes)
        cls.last.related.add(cls.first, cls.private)
        for pos in (1, 4):
            ArticleImage.objects.create(
                article=cls.last,
                position=pos,
                image=f"images/{pos}.jpg",
                alt_text="[stat 42] <em>Image</em>",
                caption="Sample",
            )
        Comment.objects.create(article=cls.last, content="Review me")
        Comment.objects.create(article=cls.last, content="Approved", is_hidden=False)

    def test_public_views_and_rss(self):
        for url in [reverse("django_blog:list"), reverse("django_blog:feed"), self.last.get_absolute_url()]:
            page = self.client.get(url)
            self.assertContains(page, "First")
            self.assertContains(page, "Утро")
            for value in ("Private", "Offline", "Staff only", "Hidden", "Future", "Secret"):
                self.assertNotContains(page, value)
        for obj in [self.off, self.staff, self.secret, self.private, self.hidden, self.future]:
            self.assertEqual(self.client.get(obj.get_absolute_url()).status_code, 404)

    def test_internal_audience(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.staff.get_absolute_url()), "Утро")
        self.assertContains(self.client.get(self.private.get_absolute_url()), "Private")
        self.assertNotContains(self.client.get(reverse("django_blog:feed")), "Private")
        self.assertEqual(self.client.get(self.secret.get_absolute_url()).status_code, 404)

    def test_detail_and_safety(self):
        page = self.client.get(self.last.get_absolute_url())
        for part in (
            'id="a-path"',
            'href="#a-path"',
            "blog-faq__item",
            "blog-stats__value",
            'src="/media/images/4.jpg"',
            "Approved",
            'href="' + self.first.get_absolute_url() + '"',
        ):
            self.assertContains(page, part)
        for part in ("[blog ", "[gallery ", "Review me", "<em>Image</em>"):
            self.assertNotContains(page, part)
        Article.objects.filter(pk=self.first.pk).update(
            rich_content='<script>bad()</script><a href="javascript:bad()">a</a>'
        )
        page = self.client.get(self.first.get_absolute_url())
        self.assertNotContains(page, "<script>bad")
        self.assertNotContains(page, 'href="javascript:')

    def test_filter_and_primary(self):
        for obj, expected in [(self.notes, self.field), (self.city, self.city)]:
            response = self.client.get(obj.get_absolute_url())
            self.assertEqual([x.card_category for x in response.context["page_obj"]], [expected])
        self.assertContains(self.client.get(self.last.get_absolute_url()), "Field")
        self.assertContains(self.client.get(self.last.get_absolute_url()), "City")

    @override_settings(DJANGO_BLOG={"PAGE_SIZE": 1})
    def test_sort_and_paging(self):
        url = reverse("django_blog:list")
        for args, obj in [
            ({}, self.last),
            ({"page": 2}, self.first),
            ({"sort": "published_at"}, self.first),
        ]:
            page = self.client.get(url, args).context["page_obj"]
            self.assertEqual(list(page), [obj])

    def test_admin_requires_permissions(self):
        url = reverse("admin:django_blog_article_change", args=[self.last.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.user.is_superuser = True
        self.user.save()
        self.assertContains(self.client.get(url), "rich_content")
