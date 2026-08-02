"""Redis, present in the stack and reachable - but not yet used for anything.

The assignment's stretch goal is to add Redis to the compose file and ping
it from the app. This is the ping, and it is deliberately all there is.

Why so little? Because a cache that nothing reads is worse than no cache:
it is a service to run, a failure mode to handle, and a source of stale
answers, in exchange for nothing. W4 is where caching actually earns its
place, and adding the read-through logic now - before there is a slow
query to make fast - would be guessing at a design.

So the goal here is narrower and honest: prove the service is up, the
connection details are right, and the app can talk to it. When W4 needs a
cache, the plumbing already works.

Note what this file does *not* do: it is not imported by `main.py`. No
route touches Redis, no request path depends on it, and the API behaves
identically whether Redis is running or not - which is the only
responsible way to add an optional dependency to a working service.
"""

import os

REDIS_URL_VAR = "REDIS_URL"


def redis_url() -> str | None:
    """The Redis connection string, or None when Redis is not configured.

    Same pattern as `DATABASE_URL`: absent means "this feature is off",
    not "crash on startup". Redis is optional infrastructure here.
    """
    url = os.environ.get(REDIS_URL_VAR, "").strip()
    return url or None


def ping() -> bool:
    """Return True if Redis answers, False if it is not configured or down.

    Deliberately swallows connection errors rather than raising. This is a
    liveness question - "can I reach it?" - and the honest answer to
    "is it there?" when the socket is refused is `False`, not a traceback.
    A caller that needs the failure reason should use `describe()`.
    """
    url = redis_url()
    if url is None:
        return False

    try:
        import redis

        client = redis.Redis.from_url(url, socket_connect_timeout=3)
        try:
            return bool(client.ping())
        finally:
            client.close()
    except Exception:
        return False


def describe() -> str:
    """A human-readable line for logs and for the compose demo.

    Kept separate from `ping()` because the two answer different
    questions: one is a boolean for code, one is a sentence for a person
    trying to work out why the boolean is False.
    """
    url = redis_url()
    if url is None:
        return f"redis: not configured (set {REDIS_URL_VAR})"

    try:
        import redis

        client = redis.Redis.from_url(url, socket_connect_timeout=3)
        try:
            client.ping()
            info = client.info("server")
            version = info.get("redis_version", "unknown")
            return f"redis: PONG from {url} (server {version})"
        finally:
            client.close()
    except Exception as error:
        return f"redis: unreachable at {url} ({type(error).__name__}: {error})"
