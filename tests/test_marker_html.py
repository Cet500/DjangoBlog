import unittest

from django_blog.content.marker_html import splice_block_replacement


class MarkerHtmlTests(unittest.TestCase):
    def test_only_marker_paragraph_is_replaced(self):
        html = "<p>До</p><p>[blog 2]</p><p>После</p>"
        start = html.index("[blog 2]")
        end = start + len("[blog 2]")
        result = splice_block_replacement(html, start, end, "<article>card</article>")
        self.assertEqual(result, "<p>До</p><article>card</article><p>После</p>")

    def test_marker_inside_text_is_lifted_out(self):
        html = "<p>См. также [blog 2] дальше</p>"
        start = html.index("[blog 2]")
        end = start + len("[blog 2]")
        result = splice_block_replacement(html, start, end, "<article>card</article>")
        self.assertEqual(result, "<p>См. также </p><article>card</article><p> дальше</p>")

    def test_marker_inside_heading_is_removed(self):
        html = "<h2>Тема [blog 2]</h2>"
        start = html.index("[blog 2]")
        end = start + len("[blog 2]")
        result = splice_block_replacement(html, start, end, "<article>card</article>")
        self.assertEqual(result, "<h2>Тема </h2>")

    def test_marker_inside_h5_is_removed(self):
        html = "<h5>Тема [blog 2]</h5>"
        start = html.index("[blog 2]")
        end = start + len("[blog 2]")
        result = splice_block_replacement(html, start, end, "<article>card</article>")
        self.assertEqual(result, "<h5>Тема </h5>")
