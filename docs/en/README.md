# DjangoBlog

[Русский](../../README.md) · **English**

[![Tests](https://github.com/Cet500/DjangoBlog/actions/workflows/tests.yml/badge.svg)](https://github.com/Cet500/DjangoBlog/actions/workflows/tests.yml)

A reusable article engine for Django. It handles rich text, publication schedules,
categories, free tags, article and product cards, galleries, FAQ, statistics,
reading time, chronological navigation and RSS. The host chooses templates,
permissions for integrations, media storage and the product catalogue.

| Starting point | Install | Entry point |
| --- | --- | --- |
| New site | `[django]` | [Native app, admin and templates](application.md) |
| Existing Django app | `[django]`, optional `[tags]` | [Adapters for existing models](integration.md) |
| Authoring tool | base package | [Content pipeline and marker reference](integration.md#content-outside-django) |
| Optional staff API | `[django]` | [Publishing and scheduling](api.md) |
| Existing database | `[django]` | [Rehearsing a verified copy](import.md) |

Install a pinned version from GitHub with `uv add` or `pip install` using
`"django-blog[django] @ git+https://github.com/Cet500/DjangoBlog.git@v0.9.3"`.
The native and integration apps are alternative installation modes. Start with
the integration app for an existing site to preserve its migration history.

## Try a local journal

Use Python 3.12 or later. Run these commands from a checkout.

```sh
uv venv
uv pip install -e ".[django]"
uv run --no-sync python example/manage.py migrate
uv run --no-sync python example/seed.py
uv run --no-sync python example/manage.py runserver
```

Open [the journal](http://127.0.0.1:8000/blog/) or create a local administrator
with `uv run --no-sync python example/manage.py createsuperuser`. The demo uses
SQLite and a disabled author account. The optional [SCEditor integration](editor.md) is enabled. No external
services are required. The example settings are for local development only.

### Explore the example

The [river walk](http://127.0.0.1:8000/blog/article/first-light/) pairs statistics with a route table. The [sketchbook](http://127.0.0.1:8000/blog/article/river-sketchbook/) shows a gallery, an inline image and eight tags. The [birdwatching story](http://127.0.0.1:8000/blog/article/reed-bed/) uses a numbered list and a quotation, while the [notebook guide](http://127.0.0.1:8000/blog/article/pencil-and-paper/) includes a packing list and a collection card. The [viaduct story](http://127.0.0.1:8000/blog/article/under-the-arches/) features an FAQ and comments.

The [seed script](../../example/seed.py) uses local SVG artwork from the repository.

The example [extends the base template](../../example/templates/django_blog/base.html) to load a [custom theme](../../example/static/field_notes/journal.css) and [overrides the gallery](../../example/templates/django_blog/gallery.html). To compare it with the default gallery, temporarily rename the gallery template in the example and restart the server. No package edits are required.

## Test

```sh
uv run --no-sync python -m unittest discover -s tests
uv run --no-sync python example/manage.py test example.tests
uv run --no-sync python example/manage.py makemigrations --check --dry-run
```

See the [changelog](CHANGELOG.md), [MIT licence](../../LICENSE) and [SCEditor licence](../../src/django_blog/editor/static/assets/sceditor/LICENSE.md).
