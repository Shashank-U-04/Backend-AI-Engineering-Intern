"""The Redis ping - and, more importantly, that nothing depends on it.

Two of these tests run everywhere. The third only runs when a Redis is
actually reachable, which in practice means inside the compose stack.
"""

import os

import pytest
from fastapi.testclient import TestClient

from app.cache import describe, ping, redis_url
from tests.conftest import USING_REDIS


def test_no_redis_configured_is_not_an_error() -> None:
    """Absent means "this feature is off", not "crash on startup".

    Redis is optional infrastructure here, and treating a missing
    optional dependency as fatal is how an optional dependency quietly
    becomes a required one.
    """
    previous = os.environ.pop("REDIS_URL", None)
    try:
        assert redis_url() is None
        assert ping() is False
        assert "not configured" in describe()
    finally:
        if previous is not None:
            os.environ["REDIS_URL"] = previous


def test_an_unreachable_redis_returns_false_rather_than_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Port 1 is reserved and nothing listens there, so this is a refused
    connection - the failure mode a real outage produces."""
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")

    assert ping() is False
    assert "unreachable" in describe()


def test_the_api_works_regardless_of_redis(client: TestClient) -> None:
    """The point of the whole stretch goal being this small.

    No route imports app.cache, so a dead cache cannot take the API with
    it. This asserts the property directly rather than trusting that I
    remembered not to wire it in.
    """
    import app.main

    assert not hasattr(app.main, "cache"), "main.py must not depend on Redis"
    assert client.get("/tasks").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.skipif(
    not USING_REDIS,
    reason="needs TEST_REDIS_URL pointing at a reachable Redis",
)
def test_a_running_redis_answers_the_ping() -> None:
    assert ping() is True
    assert "PONG" in describe()
