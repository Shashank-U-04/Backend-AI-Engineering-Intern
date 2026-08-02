"""Stage 2 - the point of the whole assignment: data outlives the process.

Last week there was a test proving tasks were gone after a restart. This
file proves the opposite, which is the only behaviour difference the
client can observe between Assignment 1 and Assignment 2.

"Restart" here means throwing away the `TestClient` and building a new
one against the same file. Nothing is cached between them - `store.py`
opens a fresh connection per operation - so the second client can only
see a task if that task is really on disk.
"""

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_a_created_task_survives_a_restart(fresh_db: Path) -> None:
    created = TestClient(app).post("/tasks", json={"title": "Buy milk"}).json()

    restarted = TestClient(app)  # a brand new client, same database file

    assert restarted.get(f"/tasks/{created['id']}").json() == created


@pytest.mark.sqlite_only
def test_a_created_task_is_really_written_to_the_file(fresh_db: Path) -> None:
    """Read it back with plain sqlite3, bypassing the app entirely.

    If this passes, the row exists in the file - not in a Python object
    the test client happens to still be holding.

    SQLite-only because it opens the storage directly. The Postgres
    equivalent lives in tests/test_postgres.py.
    """
    TestClient(app).post("/tasks", json={"title": "Buy milk"})

    connection = sqlite3.connect(fresh_db)
    try:
        titles = [row[0] for row in connection.execute("SELECT title FROM tasks")]
    finally:
        connection.close()

    assert "Buy milk" in titles


def test_an_update_survives_a_restart(fresh_db: Path) -> None:
    TestClient(app).put("/tasks/2", json={"done": True})

    assert TestClient(app).get("/tasks/2").json()["done"] is True


def test_a_delete_survives_a_restart(fresh_db: Path) -> None:
    """The one that caught the in-memory version out.

    Last week a deleted task came *back* after a restart, because the
    list was rebuilt from the seed data every boot. Here, gone is gone.
    """
    TestClient(app).delete("/tasks/1")

    restarted = TestClient(app)

    assert restarted.get("/tasks/1").status_code == 404
    assert len(restarted.get("/tasks").json()) == 2


def test_restarting_does_not_resurrect_the_seed_tasks(fresh_db: Path) -> None:
    """Startup must not re-seed a database that already has rows.

    The in-memory version rebuilt its list from SEED_TASKS on every boot.
    If this app did that, restarting would duplicate the examples.
    """
    TestClient(app).post("/tasks", json={"title": "Buy milk"})

    with TestClient(app):  # the context manager runs startup again
        pass

    assert len(TestClient(app).get("/tasks").json()) == 4
