import unittest
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace

from django_blog.contracts import (
    format_utc,
    parse_publish_at,
    publication_fields,
    publication_response,
)


class PublicationWireTests(unittest.TestCase):
    def test_strict_zoned_timestamps(self):
        for value in (
            True,
            "",
            3,
            "2024-02-31T12:19:00Z",
            "2024-01-01T04:20:00",
            "2024-01-01T04:20:00+05:80",
            "2024-01-01T04:20:00.1234567Z",
            "9999-12-31T23:59:59-05:00",
            "0001-01-01T00:00:00+05:00",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_publish_at(value)
        self.assertIsNone(parse_publish_at(None))
        self.assertEqual(
            parse_publish_at("2030-01-01T01:00:00+03:00"), datetime(2029, 12, 31, 22, tzinfo=UTC)
        )

    def test_response_styles_and_fields(self):
        deadline = datetime(2030, 2, 1, 1, 0, 0, 400000, timezone(timedelta(hours=1)))
        post = SimpleNamespace(pk=17, slug="winter", get_absolute_url=lambda: "/winter/")
        self.assertEqual(format_utc(deadline), "2030-02-01T00:00:00.4Z")
        self.assertEqual(
            publication_response(post, deadline, trim=False)["publish_at"], "2030-02-01T00:00:00.400000Z"
        )
        self.assertEqual(
            publication_response(post, None, url="/other/"),
            {
                "article_id": 17,
                "slug": "winter",
                "url": "/other/",
                "status": "published",
                "publish_at": None,
            },
        )
        self.assertTrue(publication_fields(deadline)["is_internal"])
        self.assertFalse(publication_fields(deadline)["is_published"])
        self.assertTrue(publication_fields(None)["is_published"])
        with self.assertRaises(ValueError):
            format_utc(datetime(2030, 1, 1))
