"""Configuration, read from the environment - never from source code.

The rule this file exists to enforce: **connection strings are not code.**
A database URL contains a password, it differs between your laptop and a
server, and it must never be committed. So it arrives as an environment
variable, and `.env` holds it locally while staying gitignored.

`.env.example` is committed instead. It has the same keys with fake
values, so anyone cloning the repo can see what they need to set without
being handed my credentials.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Loaded once, at import. `override=False` is deliberate: a variable
# already set in the real environment wins over the file, because that is
# how a container passes configuration in - docker-compose sets
# DATABASE_URL directly and there is no .env inside the image.
load_dotenv(PROJECT_ROOT / ".env", override=False)

DATABASE_URL_VAR = "DATABASE_URL"
DB_PATH_ENV_VAR = "TASKS_DB_PATH"

SUPABASE_URL_VAR = "SUPABASE_URL"
SUPABASE_KEY_VAR = "SUPABASE_KEY"

# Where SQLite puts its file when DATABASE_URL is not set.
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "tasks.db"


def database_url() -> str | None:
    """The Postgres connection string, or None to fall back to SQLite.

    One variable decides the backend. Set it and you are on Postgres; do
    not and you are on the SQLite file from Week 3 A1. That is the entire
    switch, and it is why `docker compose up` needs no code change to run
    the API against a different database than `uvicorn` does.
    """
    url = os.environ.get(DATABASE_URL_VAR, "").strip()
    return url or None


def sqlite_path() -> Path:
    """Where `tasks.db` lives.

    Read on every call rather than once at import, so a test can redirect
    it after this module has already been loaded.
    """
    return Path(os.environ.get(DB_PATH_ENV_VAR) or DEFAULT_SQLITE_PATH)


def backend_name() -> str:
    """Which backend is active, for logs and the /health response."""
    return "postgres" if database_url() else "sqlite"


def supabase_url() -> str | None:
    """The Supabase project URL, or None when auth is not configured."""
    return os.environ.get(SUPABASE_URL_VAR, "").strip() or None


def supabase_key() -> str | None:
    """The Supabase **anon** key, or None when auth is not configured.

    Anon, not `service_role`. The anon key is designed to be handed to
    browsers; it can only do what an unauthenticated user may do, and
    every privileged action still has to present a user's token. The
    `service_role` key bypasses all of that, which is why it never
    appears in this repo, in `.env.example`, or in any error message.
    """
    return os.environ.get(SUPABASE_KEY_VAR, "").strip() or None


def auth_configured() -> bool:
    """True when both Supabase variables are present.

    Same convention as `DATABASE_URL` and `REDIS_URL`: absent means "this
    feature is off", not "crash on startup". The task endpoints predate
    auth and still work without it - only the `/auth` and `/protected`
    routes need an identity provider, and they say so with a 503 rather
    than taking the whole service down at boot.
    """
    return supabase_url() is not None and supabase_key() is not None
