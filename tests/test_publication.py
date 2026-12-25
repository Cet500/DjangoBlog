"""Unit checks for the canonical publication rule."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from django_blog.publication import (
    display_datetime,
    is_public_article,
    is_staff_visible_article,
    show_updated_at,
)

NOW = datetime(2026, 12, 21, 0, 0, tzinfo=timezone.utc)
CREATED = NOW - timedelta(days=2)


class PublicationTests(unittest.TestCase):
    def test_display_datetime_prefers_published_at(self):
        published = NOW - timedelta(hours=1)
        self.assertEqual(display_datetime(published, CREATED), published)
        self.assertEqual(display_datetime(None, CREATED), CREATED)

    def test_updated_at_within_five_seconds_is_hidden(self):
        self.assertFalse(show_updated_at(CREATED, CREATED + timedelta(seconds=5)))
        self.assertTrue(show_updated_at(CREATED, CREATED + timedelta(seconds=6)))

    def test_public_reader_needs_all_flags_and_due_date(self):
        kwargs = dict(
            is_shown=True,
            is_internal=False,
            is_published=True,
            published_at=NOW - timedelta(minutes=1),
            now=NOW,
        )
        self.assertTrue(is_public_article(**kwargs))
        self.assertFalse(is_public_article(**{**kwargs, "is_shown": False}))
        self.assertFalse(is_public_article(**{**kwargs, "is_internal": True}))
        self.assertFalse(is_public_article(**{**kwargs, "is_published": False}))
        self.assertFalse(is_public_article(**{**kwargs, "published_at": None}))
        self.assertFalse(is_public_article(**{**kwargs, "published_at": NOW + timedelta(minutes=1)}))

    def test_staff_see_active_internal_and_nobody_sees_inactive(self):
        self.assertTrue(
            is_staff_visible_article(
                is_shown=True,
                is_internal=True,
                is_published=False,
                published_at=None,
                now=NOW,
            )
        )
        self.assertFalse(
            is_staff_visible_article(
                is_shown=False,
                is_internal=True,
                is_published=False,
                published_at=None,
                now=NOW,
            )
        )
        self.assertFalse(
            is_staff_visible_article(
                is_shown=True,
                is_internal=False,
                is_published=False,
                published_at=None,
                now=NOW,
            )
        )


if __name__ == "__main__":
    unittest.main()
