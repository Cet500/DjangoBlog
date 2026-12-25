from unittest import TestCase

from django_blog.content import (
    Limits,
    MarkerError,
    calculate_reading_time_minutes,
    prepare,
    render,
    validate,
)


class ContentTests(TestCase):
    def test_roundtrip(self):
        html = (
            "<h1>Overview [product sample.item 2]</h1><p>[image 1]</p><p>[gallery 2 3]</p>"
            "<p>[faq][q]Why?[/q][a]Read on[/a][/faq]</p>"
            "<p>[stats][stat 42]Answers[/stat][/stats]</p>"
            "<p>[blog 5]</p><p>[product sample.item 12]</p>"
        )
        clean, toc = prepare(html)
        self.assertEqual(toc[0]["anchor"], "overview")
        validate(clean, positions={1, 2, 3}, models={"sample.item"})
        result = render(
            clean,
            articles={5: "Example"},
            render_card=lambda title: f"<b>{title}</b>",
            render_products=lambda keys: [f"<div>Item {pk}</div>" for model, pk in keys],
            render_image=lambda n: f"<figure>{n}</figure>",
            render_gallery=lambda a, b, i: f"<div>Slides {a} to {b}</div>",
        )
        for token in ("<details", "Answers", "<b>Example</b>", "Item 12", "Slides 2 to 3", "<figure>1"):
            self.assertIn(token, result)
        self.assertNotIn("[product", result)

    def test_portable_validation(self):
        for text in (
            "[faq][q]Q[/q][/faq]",
            "[stat 1]A[/stat]",
            "[gallery 4 2]",
            "[product other.item 1]",
            "[faq][q]Why?[/q][a] [/a][/faq]",
            "[blog 0]",
            "[stats]" + "[stat 1]x[/stat]" * 5 + "[/stats]",
        ):
            with self.subTest(text=text), self.assertRaises(MarkerError):
                validate(text, models={"sample.item"})
        validate("[faq][question]Q[/question][answer]<em>A</em>[/answer][/faq]")
        with self.assertRaises(MarkerError):
            validate("[blog 1]", limits=Limits(articles=0))
        with self.assertRaises(MarkerError):
            validate("[gallery 1 4]", positions={1})

    def test_limits_and_reading_speed(self):
        for marker in ("[blog {}]", "[image {}]", "[gallery 1 {}]"):
            self.assertEqual(render("<p>" + marker.format("9" * 5000) + "</p>"), "")
        self.assertEqual(calculate_reading_time_minutes("[gallery 1 7]"), 2)
        self.assertEqual(calculate_reading_time_minutes("[gallery 1 7]", image_seconds=5), 1)

    def test_attributes_are_not_content(self):
        result = render('<a title="[fa check]">Safe</a>')
        self.assertNotIn("<i ", result)
        self.assertIn("Safe", result)
