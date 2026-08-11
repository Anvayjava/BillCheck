"""In-process TTL cache for the ballot explain pipeline. billcheck has no
Redis; this mirrors Candid's cache.py interface (get/set with TTL,
degrade-gracefully-on-miss) with a plain dict instead. Not shared across
worker processes — fine for a single-process dev/demo deployment."""

import time

_store: dict[str, tuple[str, float]] = {}


def get_cache(key: str) -> str | None:
    entry = _store.get(key)
    if entry is None:
        return None
    value, expires_at = entry
    if time.monotonic() > expires_at:
        del _store[key]
        return None
    return value


def set_cache(key: str, value: str, ttl: int = 3600) -> None:
    _store[key] = (value, time.monotonic() + ttl)
