from django.test import SimpleTestCase, override_settings

from django_blog.checks import check_blog


class SettingsChecks(SimpleTestCase):
    @override_settings(DJANGO_BLOG={"PRODUCTS": {"badkey": {}, "library.book": {"fields": None}}})
    def test_bad_card_types_return_configuration_errors(self):
        self.assertEqual([e.id for e in check_blog(None)], ["django_blog.E003", "django_blog.E003"])

    @override_settings(DJANGO_BLOG={"RENDERER": "wrong.path", "FETCH_HITS": 3, "TOPIC_LIMIT": True})
    def test_bad_callbacks_and_limits(self):
        self.assertCountEqual(
            [e.id for e in check_blog(None)], ["django_blog.E005", "django_blog.E005", "django_blog.E001"]
        )
