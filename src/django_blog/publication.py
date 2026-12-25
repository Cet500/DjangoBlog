"""Publication visibility and article dates.

Contract:
- is_shown: the article is active at all;
- is_internal: only site staff may see it;
- is_published: the article has gone out into the world;
- published_at is the moment it became public;
- a new article published immediately, with no explicit date, uses created_at;
- publishing an existing draft later uses that later moment;
- a future publish_at becomes published_at when the article goes out;
- a public reader sees the article only when it is shown, not internal,
  published, and published_at is set and not in the future;
- nobody sees an inactive article;
- staff see an active internal article, including one that is not yet published;
- an unpublished article that is not internal waits unseen;
- display date is published_at, otherwise created_at;
- updated_at is shown only when it differs from created_at by more than 5 seconds.
"""

from __future__ import annotations

from datetime import datetime, timedelta

UPDATED_AT_TOLERANCE = timedelta(seconds=5)


def display_datetime(published_at: datetime | None, created_at: datetime | None) -> datetime | None:
    return published_at or created_at


def show_updated_at(created_at: datetime | None, updated_at: datetime | None) -> bool:
    if created_at is None or updated_at is None:
        return False
    delta = updated_at - created_at
    if delta < timedelta(0):
        delta = -delta
    return delta > UPDATED_AT_TOLERANCE


def is_public_article(
    *,
    is_shown: bool,
    is_internal: bool,
    is_published: bool,
    published_at: datetime | None,
    now: datetime,
) -> bool:
    if not is_shown or is_internal or not is_published or published_at is None:
        return False
    return published_at <= now


def is_staff_visible_article(
    *,
    is_shown: bool,
    is_internal: bool,
    is_published: bool,
    published_at: datetime | None,
    now: datetime,
) -> bool:
    if not is_shown:
        return False
    if is_internal:
        return True
    return is_public_article(
        is_shown=is_shown,
        is_internal=is_internal,
        is_published=is_published,
        published_at=published_at,
        now=now,
    )
