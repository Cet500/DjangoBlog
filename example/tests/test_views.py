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

    def test_icon_in_contents_uses_escaped_label_and_same_anchor(self):
        self.first.rich_content = "<h2>[fa solid check] Notes &amp; &lt;examples&gt;</h2>"
        self.first.save(update_fields=["rich_content"])
        response = self.client.get(self.first.get_absolute_url())
        self.assertNotContains(response, "[fa ")
        self.assertContains(response, 'class="fa-solid fa-check toc-fa"', count=1)
        self.assertContains(response, 'href="#notes-examples"')
        self.assertContains(response, 'id="notes-examples"')
        self.assertContains(response, "Notes &amp; &lt;examples&gt;", count=2)
        self.assertNotContains(response, "<examples>")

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

    def test_existing_template_callbacks_use_actual_image_positions(self):
        from django.utils.html import format_html

        from django_blog.rendering import HostRenderer

        def picture(image, *, alt, css_class, loading):
            return format_html(
                '<img class="{}" loading="{}" src="{}" alt="{}">', css_class, loading, image.image.url, alt
            )

        renderer = HostRenderer(
            public_articles=Article.objects.published,
            card=lambda post: format_html("<b>{}</b>", post.title),
            picture=picture,
            gallery_template="test_gallery.html",
        )
        self.last.rich_content = (
            "<h2>  An old heading  </h2>[gallery 1 9223372036854775807][blog %d]" % self.first.pk
        )
        with self.settings(DJANGO_BLOG={"RENDERER": renderer}):
            html = self.last.rich_content_html
        self.assertIn("  An old heading  </h2>", html)
        self.assertEqual(html.count("<img "), 2)
        self.assertEqual(html.count('loading="eager"'), 1)
        self.assertIn("<b>First</b>", html)
        self.assertNotIn("<em>Image</em>", html)

    def test_staff_categories_are_never_cached_as_public_content(self):
        self.client.force_login(self.user)
        for url in (reverse("django_blog:list"), self.last.get_absolute_url()):
            response = self.client.get(url)
            self.assertContains(response, self.staff.title)
            self.assertIn("private", response.headers.get("Cache-Control", ""))
            self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_card_links_accept_only_web_urls(self):
        from django_blog.product_embed import card_data

        config = {"fields": {"title": "title", "url": "slug"}}
        for url in ("/book/2/", "https://book.example.org/2", "book-2"):
            self.city.slug = url
            self.assertEqual(card_data(self.city, config)["url"], url)
        for url in ("javascript:void(0)", " DATA:text/html,Hello", "https://[bad", "file:///test"):
            self.city.slug = url
            self.assertIsNone(card_data(self.city, config))

    def test_product_card_only_uses_public_mapping(self):
        self.last.rich_content = (
            f"[product django_blog.category {self.city.pk}][product django_blog.category {self.staff.pk}]"
        )
        self.assertIn("City", self.last.rich_content_html)
        self.assertNotIn("Staff only", self.last.rich_content_html)
