# New Django projects

Install a tagged build and commit the resolved dependency lock. For example, with uv and Git installed:

```sh
uv add "django-blog[django] @ git+https://github.com/Cet500/DjangoBlog.git@v0.9.3"
```

Use a standard Django project with auth, sessions, staticfiles, admin and the
request and authentication context processors. Keep `USE_TZ = True`. The app uses
`AUTH_USER_MODEL`. Configure your own database, media storage and static files.

```python
# settings.py
INSTALLED_APPS += ["django_blog"]
DJANGO_BLOG = {
    "TITLE": "Field Notes",
    "DESCRIPTION": "A journal about walking.",
    "PAGE_SIZE": 10,
    "FEED_LIMIT": 20,
    "TOPIC_LIMIT": 5,
    "RELATED_LIMIT": 6,
    "ARTICLE_LIMIT": 3,
    "PRODUCT_LIMIT": 5,
    "WORDS_PER_MINUTE": 160,
    "IMAGE_SECONDS": 10,
    "COMMENTS": False,
}

# urls.py
from django.urls import include, path
urlpatterns += [path("blog/", include("django_blog.urls"))]
```

Run `python manage.py check`, `python manage.py migrate` and your regular static
collection step. Add an article in admin. The application provides URL names
`django_blog:list`, `detail`, `category`, `tag` and `feed` under the same namespace.
Keep the namespace when overriding templates. Put replacements in
`templates/django_blog/` on the host. See the [example](../../example/urls.py).

## Publication

A public article must be shown, published, non-internal and have a publication
timestamp at or before the current time. Active staff may see shown internal
content. Internal categories hide their own labels and listings. Mark the article
itself internal to restrict access. An inactive category is hidden from all readers.
The RSS feed, embedded articles, related articles and neighbors use the public set.

Publishing a new article sets its original date. Setting `publish_at` schedules a
public release. The scheduler clears the internal flag when the deadline arrives
and preserves the intended time even when invoked late. A hidden article stays
hidden. To process schedules, run `python manage.py blog_publish_due` periodically
or append `django_blog.middleware.ScheduledPublishMiddleware` to `MIDDLEWARE`.
The middleware needs traffic. Multiple workers can safely attempt the same
deadline. Connect to `django_blog.scheduler.article_published` for post-commit
notifications from the scheduler.

Check stored durations after changing reading speed or image costs with
`python manage.py blog_recalculate_reading`. The command reports differences.
Use `--apply` to update the duration column only.

## Content and customization

- Use `article.set_categories([primary, secondary])` for explicit ordering. The list
  shows the selected category when filtering, otherwise the first visible one.
  Detail pages list all visible categories. Tags have a separate relation.
- Use `article.related.add(other)` for a directed relationship. Ordinary M2M
  writes and admin validate limits. Bulk writes bypass Django signals and must
  be validated separately.
- The admin uses a plain textarea by default. Add `"django_blog.editor"` to
  `INSTALLED_APPS` to use the [bundled SCEditor assets](editor.md).
  To provide your own editor build, set `EDITOR_JS` and `EDITOR_CSS` to lists of host static paths.
  Include the editor and its XHTML, undo and icon extensions in dependency order.
  Keep the editor assets under `assets/sceditor/`. The host supplies the marker
  extension, themes and preview stylesheet. The package supplies initialization.
- See the [registry example](integration.md) for product cards. The demo maps a
  public collection. The host can register several types with different templates.
- Set `FETCH_HITS` to a callable or dotted path returning a mapping of local URL
  paths to counts to enable popularity sorting. The host owns view tracking.
- Set `COMMENTS` to show approved comments. New comments are hidden by default.
  Comment submission and abuse prevention belong to the host.
- Serve user uploads as untrusted content on a separate media origin. Use
  a stable application secret and your own production settings.
