import unittest

from django_blog.content.image_markers import replace_image_markers


class ImageMarkerTests(unittest.TestCase):
    def test_marker_is_replaced_and_missing_is_removed(self):
        html = "<p>[image 1]</p><p>[image 2]</p>"
        rendered = replace_image_markers(
            html,
            render_image=lambda position: f"<figure>{position}</figure>" if position == 1 else "",
        )
        self.assertEqual(rendered, "<figure>1</figure>")

    def test_marker_inside_text_is_lifted_out(self):
        html = "<p>См. [image 1] дальше</p>"
        rendered = replace_image_markers(html, render_image=lambda position: "<figure>1</figure>")
        self.assertEqual(rendered, "<p>См. </p><figure>1</figure><p> дальше</p>")

    def test_marker_inside_h5_is_removed(self):
        html = "<h5>Тема [image 1]</h5>"
        rendered = replace_image_markers(html, render_image=lambda position: "<figure>1</figure>")
        self.assertEqual(rendered, "<h5>Тема </h5>")
