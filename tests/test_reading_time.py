"""Unit checks for the canonical reading-time rule."""

from __future__ import annotations

import unittest

from django_blog.content.reading_time import (
    calculate_reading_time_minutes,
    plain_text_from_rich_html,
)


class ReadingTimeTests(unittest.TestCase):
    def test_visible_media_and_text_are_rounded_together(self):
        minutes = calculate_reading_time_minutes
        self.assertEqual(minutes("word " * 133 + "[image 1]"), 1)
        self.assertEqual(minutes("word " * 134 + "[image 1]"), 2)
        self.assertEqual(minutes("[gallery 1 6]"), 1)
        self.assertEqual(minutes("[gallery 1 6]<img src='a'>"), 2)
        self.assertEqual(minutes("[gallery 1 7]", positions={1, 7}), 1)
        self.assertEqual(minutes("[gallery 1 7]", positions={1}), 0)
        self.assertEqual(minutes("[gallery 4 4]", positions={4}), 1)
        self.assertEqual(minutes("[gallery 4 2][image 9]", positions={4}), 0)
        self.assertEqual(minutes("<h2>[image 1]</h2>[fa plus][blog 2]"), 0)
        self.assertEqual(
            plain_text_from_rich_html(
                "[faq][q]Why?[/q][a]Yes[/a][/faq][stats][stat 25%]Paid[/stat][/stats]"
            ),
            "Why? Yes Paid",
        )

    def test_empty_is_zero(self):
        self.assertEqual(calculate_reading_time_minutes(""), 0)
        self.assertEqual(calculate_reading_time_minutes(None), 0)

    def test_exactly_160_words_is_one_minute(self):
        words = " ".join(f"word{i}" for i in range(160))
        self.assertEqual(calculate_reading_time_minutes(f"<p>{words}</p>"), 1)

    def test_161_words_is_two_minutes(self):
        words = " ".join(f"word{i}" for i in range(161))
        self.assertEqual(calculate_reading_time_minutes(f"<p>{words}</p>"), 2)

    def test_html_scripts_and_entities_are_stripped(self):
        words = " ".join(f"word{i}" for i in range(160))
        html = (
            f"<p>{words}</p>"
            "<script>var x = 'ignored words here';</script>"
            "<style>.x { display: none; }</style>"
            "<p>100&nbsp;000</p>"
        )
        self.assertEqual(calculate_reading_time_minutes(html), 2)

    def test_plain_text_collapses_whitespace(self):
        self.assertEqual(plain_text_from_rich_html("<p>one</p>\n<p>two</p>"), "one two")

    def test_no_cap_at_sixty(self):
        words = " ".join(["word"] * 20000)
        self.assertEqual(calculate_reading_time_minutes(f"<p>{words}</p>"), 125)

    def test_speed_must_be_positive(self):
        with self.assertRaises(ValueError):
            calculate_reading_time_minutes("<p>word</p>", speed_wpm=0)


if __name__ == "__main__":
    unittest.main()
