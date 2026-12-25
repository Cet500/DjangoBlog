import unittest

from django_blog.content.fa_markers import replace_fa_icon_markers


class FaMarkerTests(unittest.TestCase):
    def test_default_style_is_solid(self):
        html = replace_fa_icon_markers("<p>Шаг [fa plus]</p>")
        self.assertIn('class="fa-solid fa-plus"', html)
        self.assertNotIn("[fa plus]", html)

    def test_explicit_styles_and_brand_alias(self):
        html = replace_fa_icon_markers("[fa regular circle-check] [fa brands telegram] [fa brand telegram]")
        self.assertIn('class="fa-regular fa-circle-check"', html)
        self.assertEqual(html.count('class="fa-brands fa-telegram"'), 2)

    def test_leading_fa_prefix_is_stripped(self):
        html = replace_fa_icon_markers("[fa solid fa-plus]")
        self.assertIn('class="fa-solid fa-plus"', html)
