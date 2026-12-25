# Verified copy from an existing application

This tool copies the common article data into empty tables in the same default
database. Keep an independent backup and rehearse on an isolated database.
The host retains its own model names, migrations, foreign keys and site-specific
fields. A copy does not switch URLs, consumers, analytics, permissions or API clients.

1. Add a dedicated migration settings module. Keep the existing blog installed.
   Replace `django_blog.integration` with `django_blog` for this module only.
   Configure `DJANGO_BLOG["IMPORT_SOURCE"] = "journal.bridge.source"`.
2. Run `manage.py migrate --plan`, review the plan, then finish migrations.
3. Run `manage.py blog_import`. It inserts, reads back every mapped field and
   rolls back the transaction. Sequences can advance on some databases.
4. Freeze source writes before the final copy. Run `manage.py blog_import --apply`
   to commit and `manage.py blog_import --verify` to compare again without writes.
   Reports contain counts and SHA-256 digests per table. Imports into nonempty
   tables are refused. No command drops or clears tables.
5. Compare URLs, access rules, custom fields, references and rendered pages before
   switching any consumers. Keep the original application available for rollback.

```python
# journal/bridge.py
from django_blog.importing import Source
from .models import Entry, Section


def source():
    return Source(
        articles=Entry.objects.all(),
        categories=Section.objects.all(),
        category_field="sections",
        category_fields={"title": "name"},
        article_fields={"cover": "picture"},
        related_field="related_entries",
        tag_field="tags",
    )
```

Keys in field maps are target field names. Values are source attribute names or
read-only callables receiving a source instance. See [the field list](../../src/django_blog/importing.py).
Source articles use integer primary keys and share the user table with the
target. Author IDs, publication state, timestamps, stored text, reading time,
table of contents, SEO fields, media names and inline image positions are copied.
No image files are moved or re-encoded. The destination must use compatible storage.
The default inline relation is `inline_images`. Categories are copied including
empty sections. Only tags attached to imported articles are copied. Links to
missing targets, missing authors, duplicate links and over-limit groups stop the
copy. Supply `primary_field` with a category ID attribute for legacy primary
categories. Set `comments` to a queryset and `comment_field` to the article
ID attribute to include moderated comments.

The tool materializes the blog in memory. Use it for modest editorial datasets
and run it against transactional tables. It does not import arbitrary custom
fields, rewrite third-party foreign keys or replace a data migration for a large
live system. Raw stored HTML is preserved for comparison and sanitized on display.
