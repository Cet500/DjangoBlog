"""Populate the local example only. Running twice keeps existing edits."""

import os
import sys
from pathlib import Path

import django


def load():
    from datetime import timedelta

    from django.contrib.auth import get_user_model
    from django.db import transaction
    from django.utils import timezone

    from django_blog.models import Article, Category, Tag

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
        tag, _ = Tag.objects.get_or_create(slug="river", defaults={"name": "river"})

        def story(slug, title, lead, body, days, *categories):
            post, created = Article.objects.get_or_create(
                slug=slug,
                defaults={
                    "author": author,
                    "title": title,
                    "short_text": lead,
                    "rich_content": body,
                    "published_at": timezone.now() - timedelta(days=days),
                    "is_published": True,
                },
            )
            if created:
                post.set_categories(categories)
                post.tags.add(tag)
            return post

        notebook = story(
            "pencil-and-paper",
            "A notebook for wet weather",
            "A soft pencil, a folded map and a freezer bag have survived four seasons in the bottom of my pack.",
            "<h2>The first page</h2><p>I draw the river on page one. Each bend has a number, which saves me writing the same place names with cold hands.</p>"
            "<h2>After the walk</h2><p>Back home I add the date and tape in a leaf or a sketch. I leave the facing page blank for the next visit.</p>",
            14,
            places[1],
        )
        birds = story(
            "reed-bed",
            "Five quiet minutes by the reeds",
            "What I heard when I stopped trying to spot the bird making all that noise.",
            "<p>The sound came from three different places in less than a minute. I sat on a dry stone and waited.</p>"
            "<p>As the wind dropped, a wren appeared on the tip of a reed. The stem bent under it like the hand of a clock.</p>",
            7,
            places[2],
        )
        story(
            "first-light",
            "Following the river at first light",
            "From the old footbridge to the weir, the towpath follows three bends in the river. Each one sounds different.",
            "<h2>Start at the footbridge</h2><p>At six the market was still closed. I took the steps to the towpath and followed a line of small wet footprints.</p>"
            "[stats][stat 4 km]Distance[/stat][stat 55 min]Walking time[/stat][stat 3]River bends[/stat][/stats]"
            "<h2>The second bend</h2><p>The railway viaduct hides a narrow stretch of reed bed. Even on a still morning the stems tick against each other.</p>"
            f"[blog {birds.pk}]<h2>Before you go</h2>"
            "[faq][q]Where does the walk finish?[/q][a]At the stone weir. A path on the far bank leads back to the market.[/a]"
            "[q]What should I bring?[/q][a]A pencil and a small notebook. The benches are usually damp before ten.[/a][/faq]"
            f"[product django_blog.category {places[1].pk}]",
            0,
            places[0],
            places[2],
        ).related.add(notebook)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ["DJANGO_SETTINGS_MODULE"] = "example.settings"
    django.setup()
    load()
