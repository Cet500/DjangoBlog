"""Standard Django admin assets, plus host-specific initialization and CSS."""

from django import forms


def editor_files(language="en", *, init="django_blog/editor_start.js", styles=(), scripts=()):
    if language not in {"en", "ru"}:
        raise ValueError("The included SCEditor build provides en and ru.")
    # All Django hosts need the same row overflow and heading rules.
    sheets = ("assets/sceditor/themes/square.min.css", "django_blog/editor_admin.css", *styles)
    css = {"all": tuple(dict.fromkeys(sheets))}
    js = (
        "assets/sceditor/sceditor.min.js",
        "assets/sceditor/icons/monocons.min.js",
        "assets/sceditor/formats/xhtml.min.js",
        "assets/sceditor/plugins/undo.min.js",
        f"assets/sceditor/languages/{language}.min.js",
        "django_blog/sceditor_init.js",
        init,
        *scripts,
    )
    return css, js


def editor_media(language="en", **options):
    css, js = editor_files(language, **options)
    return forms.Media(css=css, js=js)
