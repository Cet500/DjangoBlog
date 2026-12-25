# Optional rich-text editor

Add `"django_blog.editor"` next to `"django_blog"` or `"django_blog.integration"`
in `INSTALLED_APPS` and run the project's normal static collection step. This
additional Django app supplies static files. It has no models or migrations.
The native admin loads the editor on article change forms. Without this app
the default admin uses a textarea. Existing hosts can also supply their own build.

The upstream editor and the [SCEditor fork](https://github.com/Cet500/SCEditor)
have independent release histories. This distribution includes an unchanged
copy of the [3.2.3-fork.5 release](https://github.com/Cet500/SCEditor/releases/tag/v3.2.3-fork.5)
under `src/django_blog/editor/static/assets/sceditor/`, including its
[original MIT licence](../../src/django_blog/editor/static/assets/sceditor/LICENSE.md).
The source archive `sceditor-3.2.3-fork.5.zip` has SHA-256
`9add967b85e24f820bd5728ef47740ee07733f9e4ad0be0b811e2d323b23d59f`.
The accompanying `version.txt` identifies that build. Installation and page
requests do not fetch JavaScript from an external service.

## Host admin

Remove any duplicate copies of the editor files from the host once
`manage.py findstatic assets/sceditor/sceditor.min.js` resolves the desired build.
Keep local preview styles and project-specific startup code. A host admin can
use the shared file list directly.

```python
from django_blog.editor.media import editor_files

class Media:
    css, js = editor_files(
        "en",
        init="journal/start.js",
        styles=("journal/admin.css",),
    )
```

The `editor_media` helper returns a Django `forms.Media` object for change forms.
Both helpers load the editor theme, then `django_blog/editor_admin.css`, then
the host styles. These rules let menus extend beyond short Django form rows
and let the editor shrink alongside a sidebar. Avoid a fixed minimum width on
the editor or text area. Add site styles through `styles` to preserve this order.
The two included languages are `en` and `ru`. The `scripts` option appends local
scripts after initialization. For the built-in admin, use `PRODUCT_STYLE` to
load a site-specific card stylesheet inside the preview frame.

The editor shows the configured product picker only when a registry is provided.
Keep object visibility inside the registry queryset. Static files are public and
must contain no credentials.
