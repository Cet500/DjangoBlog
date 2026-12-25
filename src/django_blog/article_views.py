"""Attach cached HTTP hits once per article collection."""


def with_view_counts(posts, *, article_path, fetch_hits):
    items = list(posts)
    if items:
        hits = fetch_hits()
        for item in items:
            item.view_count = int(hits.get(article_path(item.slug), 0)) if item.slug else 0
    return items
