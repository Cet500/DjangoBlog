"""Populate the local example only. Running twice keeps existing edits."""

import os
import sys
from pathlib import Path

import django


def load():
    from datetime import timedelta

    from django.contrib.auth import get_user_model
    from django.core.files.base import ContentFile
    from django.core.files.storage import default_storage
    from django.db import transaction
    from django.utils import timezone

    from django_blog.models import Article, ArticleImage, Category, Comment, Tag

    def illustration(name):
        data = (Path(__file__).parent / "art" / f"{name}.svg").read_bytes()
        path = f"field-notes/{name}.svg"
        if not default_storage.exists(path):
            return default_storage.save(path, ContentFile(data))
        return path

    with transaction.atomic():
        author, created = get_user_model().objects.get_or_create(
            username="field-writer", defaults={"first_name": "Sam", "last_name": "Reed", "is_active": False}
        )
        if created:
            author.set_unusable_password()
            author.save()
        places = []
        for title, description in [
            ("Walks", "Routes for early mornings and late afternoons."),
            ("Fieldcraft", "Practical techniques for a notebook you will actually use."),
            ("Wildlife", "Observations from the path, the reed beds and the riverbank."),
        ]:
            places.append(
                Category.objects.get_or_create(
                    slug=title.lower(), defaults={"title": title, "description": description}
                )[0]
            )
        walks, fieldcraft, wildlife = places

        def story(
            slug, title, lead, body, days, categories, cover, labels, *, images=(), comments=(), related=()
        ):
            post, created = Article.objects.get_or_create(
                slug=slug,
                defaults={
                    "author": author,
                    "title": title,
                    "short_text": lead,
                    "rich_content": body,
                    "cover": lambda: illustration(cover),
                    "published_at": timezone.now() - timedelta(days=days),
                    "is_published": True,
                },
            )
            if not created:
                return post
            post.set_categories(categories)
            for label in ("river", *labels):
                post.tags.add(Tag.objects.get_or_create(slug=label, defaults={"name": label})[0])
            if related:
                post.related.add(*related)
            for position, (name, alt, caption) in enumerate(images, start=1):
                ArticleImage.objects.create(
                    article=post, position=position, image=illustration(name), alt_text=alt, caption=caption
                )
            for name, content in comments:
                Comment.objects.create(article=post, name=name, content=content, is_hidden=False)
            return post

        notebook = story(
            "pencil-and-paper",
            "A notebook for wet weather",
            "A soft pencil, a folded map and a freezer bag have survived four seasons in the bottom of my pack.",
            "<h2>What’s in the bag?</h2>"
            "<ul><li>A soft pencil, sharpened at both ends</li><li>A pocket notebook with stitched pages</li>"
            "<li>A folded map of the river</li></ul>"
            "<h2>The first page</h2><p>I draw the river on page one. Each bend has a number, which saves me writing the same place names with cold hands.</p>"
            "<h2>After the walk</h2><p>Back home I add the date and tape in a leaf or a sketch. I leave the facing page blank for the next visit.</p>"
            f"[product django_blog.category {fieldcraft.pk}]",
            14,
            [fieldcraft],
            "notebook",
            ["maps", "sketching", "fieldwork"],
            comments=[
                ("Nora Bell", "Sharpening both ends saved me a long walk back to the car last Sunday.")
            ],
        )
        birds = story(
            "reed-bed",
            "Five quiet minutes by the reeds",
            "What I heard when I stopped trying to spot the bird making all that noise.",
            "<p>The sound came from three different places in less than a minute. I sat on a dry stone and waited.</p>"
            "<p>As the wind dropped, a wren appeared on the tip of a reed. The stem bent under it like the hand of a clock.</p>"
            "<h2>How I remember a call</h2>"
            "<ol><li>Mark the bend on the map.</li><li>Tap out the rhythm.</li>"
            "<li>Write down the sound in syllables before the next bird cuts in.</li></ol>"
            "<blockquote>Three quick notes, a pause, then a trill that ran the length of the reed bed.</blockquote>",
            7,
            [wildlife],
            "wren",
            ["birds", "wetlands", "dawn"],
            comments=[
                (
                    "Leo Park",
                    "I tried tapping the rhythm on my notebook. It really helped me pick out the wren.",
                )
            ],
            related=[notebook],
        )
        bridge = story(
            "under-the-arches",
            "A seat beneath the viaduct",
            "The best view of the old railway bridge is easy to miss. Look for a low wall just past the steps.",
            "<p>The first arch frames the reed bed. A few steps further on, the whole bridge comes into view.</p>"
            "<h2>Before you go</h2>"
            "[faq][q]Which bank should I follow?[/q][a]Stay on the market side until you pass the first arch.[/a]"
            "[q]When does the light reach the wall?[/q][a]By mid-morning the sun clears the trees. The stones are usually dry by then.[/a]"
            "[q]Can I walk back a different way?[/q][a]Cross at the weir and follow the far bank towards the market.[/a][/faq]",
            10,
            [walks],
            "bridge",
            ["walking", "sketching", "railway"],
            comments=[
                ("Mira Chen", "Can you see all three arches from the wall?"),
                ("Sam Reed", "Yes. Sit near the downstream end to keep the willow out of the picture."),
            ],
        )
        sketches = story(
            "river-sketchbook",
            "Three sketches from the riverbank",
            "An hour by the river, three small drawings and a map of where I stood.",
            "<p>I took a single sheet of paper, folded it in thirds and gave each stop one panel.</p>"
            "<h2>From the bend to the bridge</h2>[gallery 1 3]"
            "<h2>Where I stopped</h2><p>At home I copied the three viewpoints into my notebook. The last two were barely a hundred steps apart.</p>[image 4]",
            3,
            [fieldcraft, wildlife],
            "evening",
            ["dawn", "walking", "birds", "maps", "sketching", "wetlands", "fieldwork"],
            images=[
                ("river", "Sun rising over a winding river", "The first bend before the mist lifted."),
                ("wren", "A wren balanced on a reed", "The wren sang twice before I saw it."),
                (
                    "bridge",
                    "A brick viaduct crossing the river",
                    "The towpath passes under the first arch.",
                ),
                (
                    "notebook",
                    "A notebook with a hand-drawn map",
                    "The dotted line marks my route along the bank.",
                ),
            ],
            related=[notebook, bridge],
        )
        story(
            "first-light",
            "Following the river at first light",
            "From the old footbridge to the weir, the towpath follows three bends in the river. Each one sounds different.",
            "<h2>Start at the footbridge</h2><p>At six the market was still closed. I took the steps to the towpath and followed a line of small wet footprints.</p>"
            "[stats][stat 4 km]Distance[/stat][stat 55 min]Walking time[/stat][stat 3]River bends[/stat][/stats]"
            "<h3>Along the towpath</h3>"
            "<table><thead><tr><th>Landmark</th><th>Distance</th><th>Time</th></tr></thead>"
            "<tbody><tr><td>Footbridge</td><td>0 km</td><td>06:00</td></tr>"
            "<tr><td>Viaduct</td><td>1.6 km</td><td>06:22</td></tr>"
            "<tr><td>Stone weir</td><td>4 km</td><td>06:55</td></tr></tbody></table>"
            "<h2>The second bend</h2><p>The railway viaduct hides a narrow stretch of reed bed. Even on a still morning the stems tick against each other.</p>"
            f"[blog {birds.pk}]<p>At the last bend the river grows louder. The roar of the weir follows me all the way back across the footbridge.</p>",
            0,
            [walks, wildlife],
            "river",
            ["dawn", "walking"],
            related=[sketches],
        )


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ["DJANGO_SETTINGS_MODULE"] = "example.settings"
    django.setup()
    load()
