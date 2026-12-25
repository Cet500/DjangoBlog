"""Unit checks for the canonical TOC rule."""

from __future__ import annotations

import unittest

from django_blog.content.toc import (
    build_toc_and_anchors,
    plain_heading_text,
    slugify_heading,
    toc_label_html,
)


class TocTests(unittest.TestCase):
    def test_generated_suffix_cannot_reuse_a_real_heading(self):
        for headings in (("Name", "Name 2", "Name"), ("Name", "Name", "Name 2")):
            with self.subTest(headings=headings):
                html = "".join(f"<h2>{item}</h2>" for item in headings)
                saved, toc = build_toc_and_anchors(html)
                self.assertEqual(len({entry["anchor"] for entry in toc}), 3)
                self.assertEqual(build_toc_and_anchors(saved), (saved, toc))

    def test_empty(self):
        self.assertEqual(build_toc_and_anchors(""), ("", []))
        self.assertEqual(build_toc_and_anchors(None), ("", []))

    def test_flat_plain_items_and_anchors(self):
        html = "<h2>Первый раздел</h2><p>x</p><h3 class='c'>Под <em>раздел</em></h3>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(
            toc,
            [
                {"level": 2, "text": "Первый раздел", "anchor": "pervyi-razdel"},
                {"level": 3, "text": "Под раздел", "anchor": "pod-razdel"},
            ],
        )
        self.assertIn('id="pervyi-razdel"', enriched)
        self.assertIn("class='c'", enriched)
        self.assertNotIn("<", toc[1]["text"])

    def test_italic_markup_is_stripped_from_toc_text(self):
        html = '<h2>Раздел <i class="fa-solid fa-plus"></i></h2>'
        _, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Раздел")
        self.assertEqual(toc[0]["anchor"], "razdel")

    def test_duplicate_headings_get_numeric_suffix(self):
        html = "<h2>Раздел</h2><h2>Раздел</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual([item["anchor"] for item in toc], ["razdel", "razdel-2"])
        self.assertIn('id="razdel-2"', enriched)

    def test_existing_id_is_replaced(self):
        html = '<h2 id="old-id">Заголовок</h2>'
        enriched, toc = build_toc_and_anchors(html)
        self.assertNotIn('id="old-id"', enriched)
        self.assertEqual(toc[0]["anchor"], "zagolovok")
        self.assertIn('id="zagolovok"', enriched)

    def test_empty_heading_left_untouched(self):
        html = "<h2>   </h2><h2>Норм</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(len(toc), 1)
        self.assertIn("<h2></h2>", enriched)

    def test_unslugifiable_heading_gets_fallback_anchor(self):
        html = "<h2>!!!</h2>"
        _, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["anchor"], "section-1")

    def test_plain_heading_text_collapses_whitespace(self):
        self.assertEqual(plain_heading_text("One\n <b>two</b>"), "One two")

    def test_slugify_heading_english(self):
        self.assertEqual(slugify_heading("First section"), "first-section")

    def test_block_markers_leave_the_heading_and_the_toc(self):
        html = "<h2>Тема [image 1] [gallery 2 4] [blog 9]</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Тема")
        self.assertEqual(toc[0]["anchor"], "tema")
        self.assertNotIn("[image", enriched)
        self.assertNotIn("[gallery", enriched)
        self.assertNotIn("[blog", enriched)
        self.assertIn('<h2 id="tema">Тема</h2>', enriched)

    def test_picture_tags_leave_the_heading(self):
        html = '<h2>Кадр <img src="/a.jpg" alt="скрыто"> <figure><img src="/b.jpg"></figure></h2>'
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Кадр")
        self.assertNotIn("<img", enriched)
        self.assertNotIn("<figure", enriched)

    def test_fa_marker_stays_for_the_icon_and_not_the_anchor(self):
        html = "<h2>Второй пункт [fa solid plus]</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Второй пункт [fa solid plus]")
        self.assertEqual(toc[0]["anchor"], "vtoroi-punkt")
        self.assertIn("[fa solid plus]", enriched)
        label = str(toc_label_html(toc[0]["text"]))
        self.assertIn('class="fa-solid fa-plus toc-fa"', label)
        self.assertNotIn("[fa", label)

    def test_heading_that_is_only_a_block_marker_is_not_in_the_toc(self):
        enriched, toc = build_toc_and_anchors("<h2>[gallery 1 3]</h2><h2>Дальше</h2>")
        self.assertEqual(len(toc), 1)
        self.assertEqual(toc[0]["text"], "Дальше")
        self.assertNotIn("[gallery", enriched)

    def test_faq_markers_leave_the_heading(self):
        html = "<h2>Тема [faq][q]Вопрос[/q][a]Ответ[/a][/faq]</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Тема")
        self.assertNotIn("[faq]", enriched)
        self.assertNotIn("Вопрос", enriched)

    def test_stats_markers_leave_the_heading(self):
        html = "<h2>Тема [stats][stat 12%]доля[/stat][/stats]</h2>"
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual(toc[0]["text"], "Тема")
        self.assertNotIn("[stats]", enriched)
        self.assertNotIn("доля", enriched)

    def test_heading_inside_stats_stays_out_of_the_toc(self):
        html = (
            "<h2>Снаружи</h2>"
            "<p>[stats]</p><h2>Внутри цифр</h2><p>[stat 3]раза[/stat]</p><p>[/stats]</p>"
            "<h2>После</h2>"
        )
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual([item["text"] for item in toc], ["Снаружи", "После"])
        self.assertIn("<h2>Внутри цифр</h2>", enriched)

    def test_heading_inside_faq_stays_out_of_the_toc(self):
        html = (
            "<h2>Снаружи</h2>"
            "<p>[faq]</p><h2>Внутри ответа</h2><p>[q]Q[/q]</p><p>[a]A[/a]</p><p>[/faq]</p>"
            "<h2>После</h2>"
        )
        enriched, toc = build_toc_and_anchors(html)
        self.assertEqual([item["text"] for item in toc], ["Снаружи", "После"])
        self.assertIn("<h2>Внутри ответа</h2>", enriched)
        self.assertNotIn('id="vnutri-otveta"', enriched)


if __name__ == "__main__":
    unittest.main()
