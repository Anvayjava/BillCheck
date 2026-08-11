import time

from app.services.ballot_cache import get_cache, set_cache


def test_set_then_get_returns_value():
    set_cache("k1", "hello", ttl=60)
    assert get_cache("k1") == "hello"


def test_expired_entry_returns_none():
    set_cache("k2", "bye", ttl=0)
    time.sleep(0.01)
    assert get_cache("k2") is None


def test_missing_key_returns_none():
    assert get_cache("does-not-exist") is None
