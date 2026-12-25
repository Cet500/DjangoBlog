# Optional publication API

Include this URL configuration only when the host needs the default staff API.
Installing the blog or the integration adapter alone exposes no API URLs.

```python
urlpatterns += [path("api/v1/", include("django_blog.api.urls"))]
```

All endpoints require an active staff user with the corresponding Django model
permission. Session authentication requires the normal Django CSRF token for writes.
For machine clients, configure `DJANGO_BLOG["API_AUTHENTICATE"]` with a dotted
path to a function `authenticate(bearer_token, permission)`. This mode accepts only
an Authorization bearer header. It never falls back to cookies. The callback
must validate the credential, expiry and scope, and return a Django user or
`None`. Use a separate least-privileged actor for each integration. Keep tokens
and rate limits in the host. Require HTTPS and configure upload size limits
in the reverse proxy and Django settings.

| Method | Path under the chosen prefix | Permission |
| --- | --- | --- |
| GET | `articles/`, `articles/<id>/` | `django_blog.view_article` |
| POST | `articles/` | `django_blog.add_article` |
| PATCH | `articles/<id>/` | `django_blog.change_article` |
| GET | `categories/` | `django_blog.view_category` |
| GET | `tags/` | `django_blog.view_tag` |

Lists support `q`, `after_id` and `limit` (1 to 100). They return `items` in
ascending ID order and `next_after_id` or null. The article directory includes
public and scheduled articles. It excludes hidden articles and ordinary drafts.
The category directory lists public active categories. The tag directory lists
available free tags.

## Create

Send a fresh lowercase UUIDv4 as the `Idempotency-Key` header for every new
submission. A JSON request can look like this:

```json
{
  "title": "Field notes",
  "short_text": "The first walk of the season.",
  "html": "<h2>The route</h2><p>[stats][stat 4 km]Distance[/stat][/stats]</p>",
  "category_ids": [2, 1],
  "tags": ["river"],
  "related_articles": ["earlier-walk"],
  "publish_at": "2032-01-03T08:30:00+02:00"
}
```

Only `title` and `html` are required. The server derives a stable slug. A missing
or null deadline publishes immediately. A scheduled deadline must be a future
RFC 3339 instant with seconds and an explicit offset. Category and tag selectors
accept either slugs (`categories`, `tags`) or IDs (`category_ids`, `tag_ids`).
Use existing entries. Related slugs must resolve to public articles.
Optional `seo` fields are `title`, `description` and `keywords`.

For uploads send a multipart request containing the same JSON in one `article`
part, plus named file parts. Add an `images` member to the document, for example
`{"cover":"front","hero":"wide","inline":[{"position":1,"part":"detail","alt_text":"Bridge","caption":"Upstream"}]}`.
Use at most 12 inline images and refer to them by position in the text. Accepted
inputs are JPEG, PNG and WebP, up to 10 MiB each, 8192 pixels per side, 24 million
pixels total per image. Keep the entire request within 32 MiB and its JSON within
256 KiB. Media storage must be configured by the host.

A successful creation returns 201, a Location header and the fields `article_id`,
`slug`, `url`, `status` and `publish_at`. An identical retry with the same actor
and key returns the original response with 200, even after scheduled publication.
A changed document or different file content under the same key returns 409.
Use the detail endpoint for the current state.

## Change

PATCH accepts a JSON subset of the fields above except `images`. Omitted fields
are preserved. An empty list clears that relation. Setting `publish_at` to null
releases a scheduled article. Article slugs remain stable. Writes with missing
references, invalid markers or invalid schedules fail before the transaction
commits. A validation response contains an `error` object with `code`, `message`
and an optional `field`.

Existing APIs can reuse `django_blog.contracts` for timestamp parsing,
publication fields, pagination, ordered slug lookups and receipts while
retaining their own wire format and authorization.
