import unittest

from django_blog.content.blog_embed import (
    collect_blog_embed_ids,
    replace_blog_embed_markers,
)


class BlogEmbedTests(unittest.TestCase):
    def test_collect_skips_self_and_duplicates(self):
        html = "<p>[blog 1]</p><p>[blog 2]</p><p>[blog 2]</p><p>[blog 3]</p><p>[blog 4]</p>"
        self.assertEqual(collect_blog_embed_ids(html, source_pk=1), [2, 3, 4])

    def test_fourth_marker_is_dropped(self):
        html = "".join(f"<p>[blog {pk}]</p>" for pk in (2, 3, 4, 5))
        rendered = replace_blog_embed_markers(
            html,
            source_pk=1,
            articles_by_id={2: "A", 3: "B", 4: "C", 5: "D"},
            render_card=lambda article: f"<article>{article}</article>",
        )
        self.assertEqual(rendered.count("<article>"), 3)
        self.assertNotIn("D", rendered)
        self.assertNotIn("[blog", rendered.lower())

    def test_missing_target_is_removed(self):
        rendered = replace_blog_embed_markers(
            "<p>[blog 9]</p>",
            source_pk=1,
            articles_by_id={},
            render_card=lambda article: f"<article>{article}</article>",
        )
        self.assertEqual(rendered, "")
        self.assertNotIn("[blog", rendered.lower())
