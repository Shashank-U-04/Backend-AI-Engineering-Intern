"""Shared test fixtures.

Every test gets its own empty database file in its own temporary
directory. That is stricter than last week's "reset the list between
tests": there is no shared state left to leak, so the suite cannot pass
or fail depending on the order it happens to run in - and no test can
touch the real `tasks.db` sitting in the project root.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import DB_PATH_ENV_VAR, init_db
from app.main import app


@pytest.fixture
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the app at a throwaway database and hand back its path.

    `database_path()` reads the environment on every call, so setting the
    variable here redirects code that was imported long before this ran.
    `monkeypatch` puts the environment back afterwards.
    """
    path = tmp_path / "tasks.db"
    monkeypatch.setenv(DB_PATH_ENV_VAR, str(path))
    yield path


@pytest.fixture
def client(db_path: Path) -> TestClient:
    """A test client backed by a freshly created, freshly seeded database.

    No teardown and no reset call: the database is a file in a temporary
    directory pytest deletes for us.
    """
    init_db()
    return TestClient(app)
