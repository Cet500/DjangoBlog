import unittest

from django_blog.content.gallery_markers import replace_gallery_markers


def _render_image(position: int) -> str:
    return f"<figure>{position}</figure>"


def _render_gallery(start: int, end: int, index: int) -> str:
    if end - start + 1 < 2:
        return ""
    return f"<div>gallery {start}-{end}-{index}</div>"


class GalleryMarkerTests(unittest.TestCase):
    def test_range_renders_carousel(self):
        html = "<p>До</p><p>[gallery 1 3]</p><p>После</p>"
        rendered = replace_gallery_markers(
            html,
            render_image=_render_image,
            render_gallery=_render_gallery,
        )
        self.assertEqual(rendered, "<p>До</p><div>gallery 1-3-1</div><p>После</p>")

    def test_equal_bounds_render_single_image(self):
        html = "<p>[gallery 2 2]</p>"
        rendered = replace_gallery_markers(
            html,
            render_image=_render_image,
            render_gallery=_render_gallery,
        )
        self.assertEqual(rendered, "<figure>2</figure>")

    def test_reversed_bounds_are_removed(self):
        html = "<p>[gallery 5 1]</p>"
        rendered = replace_gallery_markers(
            html,
            render_image=_render_image,
            render_gallery=_render_gallery,
        )
        self.assertEqual(rendered, "")

    def test_marker_inside_h5_is_removed(self):
        html = "<h5>Тема [gallery 1 2]</h5>"
        rendered = replace_gallery_markers(
            html,
            render_image=_render_image,
            render_gallery=_render_gallery,
        )
        self.assertEqual(rendered, "<h5>Тема </h5>")
