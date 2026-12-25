"""Optional HTTP hit counts. Callers provide the cache and data source."""

from __future__ import annotations

import logging
from collections.abc import Mapping

logger = logging.getLogger(__name__)
CACHE_KEY = "blog:article_hits:v1"
UNAVAILABLE_SENTINEL = "__unavailable__"
_MISS = object()


def normalize(rows):
    result = {}
    for raw_path, raw_count in rows:
        path = str(raw_path or "").strip()
        try:
            count = int(raw_count or 0)
        except (ValueError, TypeError):
            continue
        if path and count > 0:
            result[path] = count
    return result


def cached_hits(*, load, cache, key=CACHE_KEY, seconds=300, negative_seconds=45, cache_miss=None):
    """Use a short negative cache on failure and never block the page on analytics."""
    try:
        if cache_miss:
            try:
                cached = cache.get(key)
            except cache_miss:
                cached = _MISS
        else:
            cached = cache.get(key, _MISS)
    except Exception:
        logger.debug("Could not read article hits cache", exc_info=True)
        cached = _MISS
    if cached == UNAVAILABLE_SENTINEL:
        return {}
    if cached is not _MISS and cached is not None:
        return normalize(cached.items()) if isinstance(cached, Mapping) else {}
    try:
        value = result = normalize(load())
        ttl = seconds
    except Exception:
        logger.debug("Could not load article hits", exc_info=True)
        value, result, ttl = UNAVAILABLE_SENTINEL, {}, negative_seconds
    try:
        cache.set(key, value, timeout=max(1, int(ttl)))
    except Exception:
        logger.debug("Could not cache article hits", exc_info=True)
    return result


def query_hits(query_result):
    """Adapt rows returned by a client's named_results method."""
    return ((row.get("path"), row.get("hits")) for row in query_result.named_results())
