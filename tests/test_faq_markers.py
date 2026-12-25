"""Unit checks for the canonical FAQ marker rule."""

from __future__ import annotations

import unittest

from django_blog.content.faq_markers import faq_block_ranges, replace_faq_markers


class FaqMarkerTests(unittest.TestCase):
    def test_pairs_become_details(self):
        html = "<p>[faq]</p><p>[q]Как хранить?[/q]</p><p>[a]В сухом месте.[/a]</p><p>[/faq]</p>"
        rendered = replace_faq_markers(html, css_class="article-faq")
        self.assertIn('<div class="article-faq">', rendered)
        self.assertIn('<details class="article-faq__item">', rendered)
        self.assertIn('<summary class="article-faq__question">Как хранить?</summary>', rendered)
        self.assertIn('<div class="article-faq__answer-inner">', rendered)
        self.assertIn("В сухом месте.", rendered)
        self.assertNotIn("[faq]", rendered)
        self.assertNotIn("[q]", rendered)
        self.assertNotIn("<p></p>", rendered)

    def test_question_and_answer_aliases(self):
        html = "<p>[faq][question]Срок?[/question][answer]Один день.[/answer][/faq]</p>"
        rendered = replace_faq_markers(html)
        self.assertIn("Срок?", rendered)
        self.assertIn("Один день.", rendered)
        self.assertIn("<details", rendered)

    def test_answer_keeps_inline_markup_and_following_paragraph(self):
        html = (
            "<p>[faq]</p>"
            "<p>[q]Что внутри?[/q]</p>"
            "<p>[a]Есть <strong>акцент</strong>.</p>"
            "<p>И второй абзац.[/a]</p>"
            "<p>[/faq]</p>"
        )
        rendered = replace_faq_markers(html)
        self.assertIn("<strong>акцент</strong>", rendered)
        self.assertIn("второй абзац", rendered)
        self.assertIn("<p>Есть <strong>акцент</strong>.</p>", rendered)
        self.assertIn("<p>И второй абзац.</p>", rendered)
        self.assertNotIn("[a]", rendered)
        self.assertNotIn("[/a]", rendered)

    def test_two_pairs_and_two_blocks(self):
        html = (
            "<p>[faq]</p><p>[q]Раз[/q]</p><p>[a]Один[/a]</p>"
            "<p>[q]Два[/q]</p><p>[a]Пара[/a]</p><p>[/faq]</p>"
            "<p>[faq]</p><p>[q]Ещё[/q]</p><p>[a]Да[/a]</p><p>[/faq]</p>"
        )
        rendered = replace_faq_markers(html)
        self.assertEqual(rendered.count("<details"), 3)
        self.assertEqual(rendered.count('class="blog-faq"'), 2)

    def test_block_inside_heading_is_removed(self):
        html = "<h2>Тема [faq][q]Скрытый[/q][a]Текст[/a][/faq]</h2><p>Дальше</p>"
        rendered = replace_faq_markers(html)
        self.assertNotIn("<details", rendered)
        self.assertNotIn("Скрытый", rendered)
        self.assertIn("Тема", rendered)
        self.assertIn("Дальше", rendered)

    def test_block_inside_text_is_lifted_out(self):
        html = "<p>Смотрите [faq][q]Вопрос[/q][a]Ответ[/a][/faq] ниже</p>"
        rendered = replace_faq_markers(html)
        self.assertIn("<p>Смотрите </p>", rendered)
        self.assertIn("<details", rendered)
        self.assertIn("<p> ниже</p>", rendered)

    def test_empty_block_is_removed(self):
        html = "<p>До</p><p>[faq]</p><p>[/faq]</p><p>После</p>"
        rendered = replace_faq_markers(html)
        self.assertNotIn("[faq]", rendered)
        self.assertNotIn("<details", rendered)
        self.assertIn("До", rendered)
        self.assertIn("После", rendered)

    def test_unclosed_tags_are_stripped_and_text_stays(self):
        html = "<p>[faq]</p><p>[q]Вопрос без закрытия</p>"
        rendered = replace_faq_markers(html)
        self.assertNotIn("[faq]", rendered)
        self.assertNotIn("[q]", rendered)
        self.assertIn("Вопрос без закрытия", rendered)
        self.assertNotIn("<details", rendered)

    def test_case_and_spaces(self):
        html = "<p>[ FAQ ]</p><p>[ Q ]Да?[/ Q ]</p><p>[ A ]Да.[/ A ]</p><p>[ / FAQ ]</p>"
        rendered = replace_faq_markers(html)
        self.assertIn("Да?", rendered)
        self.assertIn("<details", rendered)

    def test_ranges_cover_closed_blocks(self):
        html = "<p>A</p><p>[faq]</p><p>[q]Q[/q]</p><p>[a]A[/a]</p><p>[/faq]</p><p>B</p>"
        ranges = faq_block_ranges(html)
        self.assertEqual(len(ranges), 1)
        start, end = ranges[0]
        self.assertTrue(html[start:].lower().startswith("[faq]"))
        self.assertTrue(html[:end].lower().endswith("[/faq]"))

    def test_fa_marker_inside_answer_stays_for_later_render(self):
        html = "<p>[faq]</p><p>[q]Иконка[/q]</p><p>[a]Шаг [fa plus][/a]</p><p>[/faq]</p>"
        rendered = replace_faq_markers(html)
        self.assertIn("[fa plus]", rendered)


if __name__ == "__main__":
    unittest.main()
