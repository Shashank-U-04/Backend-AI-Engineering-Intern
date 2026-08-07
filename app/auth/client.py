"""The Supabase client, built once from the environment.

Two jobs, kept apart on purpose - the same split as `app/cache.py`:

* `build_client()` returns something the rest of the code can call, or
  None when Supabase is not configured.
* `describe()` returns a sentence for a human reading the startup log,
  and is the only thing here that actually touches the network.

`create_client()` does no I/O - it just remembers a URL and a key - so
"the client was created" is not evidence of anything. Stage 0 asks the
server to say it is connected to Supabase, so `describe()` earns that by
calling GoTrue's own `/health` endpoint and reporting what came back.
"""

import httpx

from app.config import (
    SUPABASE_KEY_VAR,
    SUPABASE_URL_VAR,
    auth_configured,
    supabase_key,
    supabase_url,
)

HEALTH_TIMEOUT_SECONDS = 5


def build_client() -> object | None:
    """Construct the Supabase client, or None when it is not configured.

    Two defaults are deliberately turned off, and both matter on a
    server:

    * `persist_session=False` - the SDK is written for a browser, where
      one client belongs to one logged-in person. Here a single client is
      shared by every request, so a session stored on it would be one
      user's credentials sitting in a global variable, handed out to
      whoever asked next. This API keeps no session at all: the token
      arrives with the request and is verified on the spot.
    * `auto_refresh_token=False` - refreshing is the client's job. A
      background thread quietly renewing somebody's token inside a
      stateless server is a surprise, not a feature.
    """
    if not auth_configured():
        return None

    # Imported here rather than at module scope so the app still starts
    # without the SDK installed when auth is switched off.
    from supabase import ClientOptions, create_client

    return create_client(
        supabase_url() or "",
        supabase_key() or "",
        options=ClientOptions(persist_session=False, auto_refresh_token=False),
    )


def describe() -> str:
    """A one-line connectivity report, phrased to finish "Server running and ...".

    Never raises, and never prints the key. A failure here is worth
    saying out loud but is not worth refusing to boot over - the task
    endpoints do not need Supabase, and a project that is briefly
    unreachable should not take the whole service down.

    It is also phrased so that the startup line stays *true* when the
    check fails. "Server running and connected to Supabase" printed
    unconditionally would be a log that lies on exactly the day you need
    it to be honest.
    """
    url = supabase_url()
    if url is None or supabase_key() is None:
        return (
            "not connected to Supabase: auth is switched off "
            f"(set {SUPABASE_URL_VAR} and {SUPABASE_KEY_VAR})"
        )

    try:
        response = httpx.get(
            f"{url}/auth/v1/health",
            headers={"apikey": supabase_key() or ""},
            timeout=HEALTH_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        version = response.json().get("version", "unknown")
        return f"connected to Supabase at {url} (GoTrue {version})"
    except Exception as error:
        return (
            f"not connected to Supabase: {url} is unreachable "
            f"({type(error).__name__}: {error})"
        )
