"""Unit checks for the canonical HTML sanitizer."""

from __future__ import annotations

import unittest

from django_blog.content.html_sanitizer import sanitize_rich_html


class HtmlSanitizerTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(sanitize_rich_html(""), "")
        self.assertEqual(sanitize_rich_html(None), "")

    def test_script_and_js_href_are_stripped(self):
        cleaned = sanitize_rich_html(
            '<p>ok</p><script>alert(1)</script><a href="javascript:alert(1)">x</a>'
        )
        self.assertNotIn("<script", cleaned)
        self.assertNotIn("javascript:", cleaned)
        self.assertIn("<p>ok</p>", cleaned)

    def test_h1_becomes_h2_and_h6_becomes_h5(self):
        cleaned = sanitize_rich_html("<h1>Title</h1><h6>Tiny</h6>")
        self.assertEqual(cleaned, "<h2>Title</h2><h5>Tiny</h5>")

    def test_h5_table_spans_and_list_start_are_kept(self):
        html = (
            "<h5>Deep</h5>"
            '<ol start="3"><li>x</li></ol>'
            '<table><tr><td colspan="2" rowspan="1">cell</td></tr></table>'
        )
        cleaned = sanitize_rich_html(html)
        self.assertIn("<h5>Deep</h5>", cleaned)
        self.assertIn('start="3"', cleaned)
        self.assertIn('colspan="2"', cleaned)
        self.assertIn('rowspan="1"', cleaned)

    def test_blank_link_gets_noopener_noreferrer(self):
        cleaned = sanitize_rich_html('<a href="https://example.com" target="_blank">x</a>')
        self.assertIn('target="_blank"', cleaned)
        self.assertIn("noopener", cleaned)
        self.assertIn("noreferrer", cleaned)

    def test_blank_link_keeps_existing_rel_tokens(self):
        cleaned = sanitize_rich_html('<a href="https://example.com" target="_blank" rel="nofollow">x</a>')
        self.assertIn("nofollow", cleaned)
        self.assertIn("noopener", cleaned)
        self.assertIn("noreferrer", cleaned)

    def test_plain_link_does_not_get_blank_rel(self):
        cleaned = sanitize_rich_html('<a href="https://example.com">x</a>')
        self.assertNotIn("noopener", cleaned)
        self.assertNotIn("target=", cleaned)


if __name__ == "__main__":
    unittest.main()
