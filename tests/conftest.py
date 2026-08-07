"""Shared test fixtures, and the switch that decides which backend runs.

The suite runs against **either** storage backend without changing a
single test:

    pytest                                            # SQLite, no server
    TEST_DATABASE_URL=postgresql://... pytest         # Postgres

That is the assignment's claim turned into something executable. If the
interface leaks - if any route or response depends on which database is
underneath - one of these two runs fails.

Import order in this file is load-bearing. `app.store` decides its
backend at import time, so the environment has to be settled *before* the
first `from app...` line. Everything above the imports is there for that
reason.
"""

import os

# --------------------------------------------------------------------
# Backend selection. Must happen before importing the app.
# --------------------------------------------------------------------
# A developer's .env sets DATABASE_URL for normal running, which would
# otherwise silently point the test suite at their real Postgres. Tests
# take control of the variable and opt in explicitly instead.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()

# Empty string rather than deleting the key: config.py loads .env with
# override=False, so a key that already exists - even empty - is left
# alone. Deleting it would let .env put it straight back.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

USING_POSTGRES = bool(TEST_DATABASE_URL)

# Redis gets the same treatment and for the same reason. A developer's
# .env points REDIS_URL at localhost, which is not where Redis is when it
# lives in a container - so inheriting it makes the ping test fail against
# a server that was never supposed to be in scope. Opt in explicitly.
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "").strip()
os.environ["REDIS_URL"] = TEST_REDIS_URL

USING_REDIS = bool(TEST_REDIS_URL)

# And Supabase, for a third and stronger reason. The other two would only
# talk to the wrong server; this one would create real accounts on a real
# project every time somebody runs `pytest`. The suite never reaches
# Supabase: route tests swap in a fake identity provider, and the real
# provider is tested against a stub SDK client. Blanking these two makes
# that structural rather than a promise - there is no credential in the
# environment for a test to accidentally use.
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_KEY"] = ""

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth.identity import get_provider  # noqa: E402
from app.config import DB_PATH_ENV_VAR  # noqa: E402
from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.store import store  # noqa: E402
from tests.fakes import FakeIdentityProvider  # noqa: E402


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Skip SQLite-only tests when the suite is pointed at Postgres.

    A handful of tests assert things that are true of SQLite specifically
    - that a file appears on disk, that `done` is stored as 0 and 1, that
    `sqlite_sequence` exists. They are worth keeping, and they are not
    claims about the API, so they sit out the Postgres run rather than
    being watered down into something that passes everywhere.
    """
    if not USING_POSTGRES:
        return

    skip = pytest.mark.skip(reason="SQLite-specific storage detail")
    for item in items:
        if "sqlite_only" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the SQLite backend at a throwaway file and hand back its path.

    Harmless when Postgres is the active backend - nothing reads it - so
    tests can depend on it unconditionally.
    """
    path = tmp_path / "tasks.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(path))
    yield path


@pytest.fixture
def fresh_db(db_path: Path) -> Path:
    """A prepared, freshly seeded database with no client attached yet.

    For tests that build their own `TestClient`s - the persistence ones,
    which simulate a restart by throwing one away and making another.

    Depending on `db_path` alone is not enough, and the difference only
    shows up on Postgres: SQLite hands every test a brand new file, so it
    is clean by construction, while Postgres is one shared server where
    the previous test's rows are still sitting there. `reset()` is what
    makes these tests mean the same thing on both backends.
    """
    init_db()
    store.reset()
    return db_path


@pytest.fixture
def identity() -> FakeIdentityProvider:
    """A fresh in-memory identity provider, with no accounts on it yet."""
    return FakeIdentityProvider()


@pytest.fixture
def auth_client(
    db_path: Path, identity: FakeIdentityProvider
) -> Iterator[TestClient]:
    """A client whose auth routes are backed by the fake provider.

    `dependency_overrides` is FastAPI's seam for exactly this. The routes
    are not modified, mocked or patched - they ask for an
    `IdentityProvider` the way they always do, and the app hands them a
    different one. Every status code, every header and every response
    body on the way out is the real thing.

    The override is undone afterwards because `app` is a module-level
    singleton shared by the whole session; leaving it in place would let
    this fixture silently define the behaviour of tests that never asked
    for it.
    """
    init_db()
    store.reset()
    app.dependency_overrides[get_provider] = lambda: identity
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(db_path: Path) -> TestClient:
    """A test client backed by a freshly seeded, empty-of-history database.

    `reset()` is what makes this work for both backends. SQLite gets a new
    file per test and barely needs it; Postgres is one shared server, so
    truncating and reseeding between tests is the only thing standing
    between this suite and order-dependent failures.
    """
    init_db()
    store.reset()
    return TestClient(app)
