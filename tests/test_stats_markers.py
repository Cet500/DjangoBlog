"""Unit checks for the canonical stats marker rule."""

from __future__ import annotations

import unittest

from django_blog.content.stats_markers import replace_stats_markers, stats_block_ranges


class StatsMarkerTests(unittest.TestCase):
    def test_items_become_a_row(self):
        html = (
            "<p>[stats]</p>"
            "<p>[stat 125%]выгоды с нами[/stat]</p>"
            "<p>[stat 99.8%]экономии на товарах[/stat]</p>"
            "<p>[/stats]</p>"
        )
        rendered = replace_stats_markers(html, css_class="article-stats")
        self.assertIn('<div class="article-stats">', rendered)
        self.assertEqual(rendered.count("article-stats__item"), 2)
        self.assertIn('<p class="article-stats__value">125%</p>', rendered)
        self.assertIn("выгоды с нами", rendered)
        self.assertNotIn("[stats]", rendered)
        self.assertNotIn("[stat", rendered)

    def test_negative_and_plain_numbers(self):
        html = (
            "<p>[stats][stat 1000]человек уже в деле[/stat][stat -999]проблем со связью[/stat][/stats]</p>"
        )
        rendered = replace_stats_markers(html)
        self.assertIn(">1000</p>", rendered)
        self.assertIn(">-999</p>", rendered)

    def test_label_keeps_inline_markup_and_fa_marker(self):
        html = "<p>[stats]</p><p>[stat 10]уже <strong>в деле</strong> [fa plus][/stat]</p><p>[/stats]</p>"
        rendered = replace_stats_markers(html)
        self.assertIn("<strong>в деле</strong>", rendered)
        self.assertIn("[fa plus]", rendered)

    def test_block_inside_heading_is_removed(self):
        html = "<h2>Тема [stats][stat 1]раз[/stat][/stats]</h2><p>Дальше</p>"
        rendered = replace_stats_markers(html)
        self.assertNotIn("article-stats", rendered)
        self.assertNotIn("blog-stats", rendered)
        self.assertNotIn(">1</p>", rendered)
        self.assertIn("Тема", rendered)

    def test_empty_block_is_removed(self):
        html = "<p>До</p><p>[stats]</p><p>[/stats]</p><p>После</p>"
        rendered = replace_stats_markers(html)
        self.assertNotIn("[stats]", rendered)
        self.assertIn("До", rendered)
        self.assertIn("После", rendered)

    def test_unclosed_tags_are_stripped_and_text_stays(self):
        html = "<p>[stats]</p><p>[stat 5]пять без закрытия</p>"
        rendered = replace_stats_markers(html)
        self.assertNotIn("[stats]", rendered)
        self.assertNotIn("[stat", rendered)
        self.assertIn("пять без закрытия", rendered)

    def test_case_and_spaces(self):
        html = "<p>[ STATS ]</p><p>[ STAT 12% ]доля[/ STAT ]</p><p>[ / STATS ]</p>"
        rendered = replace_stats_markers(html)
        self.assertIn(">12%</p>", rendered)
        self.assertIn("доля", rendered)

    def test_value_is_escaped(self):
        html = "<p>[stats][stat 1&lt;2]меньше[/stat][/stats]</p>"
        rendered = replace_stats_markers(html)
        self.assertIn("1&lt;2", rendered)
        self.assertNotIn("<2", rendered)

    def test_fifth_item_is_dropped(self):
        html = (
            "<p>[stats]</p>"
            "<p>[stat 1]один[/stat]</p>"
            "<p>[stat 2]два[/stat]</p>"
            "<p>[stat 3]три[/stat]</p>"
            "<p>[stat 4]четыре[/stat]</p>"
            "<p>[stat 5]пять[/stat]</p>"
            "<p>[/stats]</p>"
        )
        rendered = replace_stats_markers(html)
        self.assertEqual(rendered.count("blog-stats__item"), 4)
        self.assertIn(">4</p>", rendered)
        self.assertNotIn("пять", rendered)
        self.assertNotIn(">5</p>", rendered)

    def test_ranges_cover_closed_blocks(self):
        html = "<p>A</p><p>[stats]</p><p>[stat 1]раз[/stat]</p><p>[/stats]</p>"
        ranges = stats_block_ranges(html)
        self.assertEqual(len(ranges), 1)
        start, end = ranges[0]
        self.assertTrue(html[start:].lower().startswith("[stats]"))
        self.assertTrue(html[:end].lower().endswith("[/stats]"))


if __name__ == "__main__":
    unittest.main()
