"""Stage 0 - the database file, the schema, and the seeding rule.

These tests never touch the API. They are about the layer underneath it:
does the file get created, does the table get created, and do the example
tasks appear exactly once no matter how often the app restarts.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app
from app.storage.sqlite import connect

# Everything here inspects SQLite's own storage - the file on disk, the
# PRAGMA output, the 0/1 booleans, sqlite_sequence. None of it is a claim
# about the API, so the Postgres run skips the module rather than pretending
# these are cross-backend truths.
pytestmark = pytest.mark.sqlite_only


def test_starting_the_app_creates_the_database(db_path: Path) -> None:
    """Startup does it, importing does not.

    `TestClient` only runs the lifespan when used as a context manager,
    which makes the before/after visible in a single test.
    """
    assert not db_path.exists()

    with TestClient(app):
        assert db_path.exists()


def test_init_creates_the_database_file(db_path: Path) -> None:
    assert not db_path.exists()

    init_db()

    assert db_path.exists()


def test_init_creates_the_tasks_table(db_path: Path) -> None:
    init_db()

    with connect() as connection:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()

    assert "tasks" in {row["name"] for row in tables}


def test_the_table_has_the_agreed_columns(db_path: Path) -> None:
    init_db()

    with connect() as connection:
        columns = connection.execute("PRAGMA table_info(tasks)").fetchall()

    assert {row["name"] for row in columns} == {
        "id",
        "title",
        "done",
        "created_at",
        "updated_at",
    }


def test_first_run_inserts_three_example_tasks(db_path: Path) -> None:
    init_db()

    with connect() as connection:
        rows = connection.execute("SELECT id, title FROM tasks ORDER BY id").fetchall()

    assert [row["id"] for row in rows] == [1, 2, 3]
    assert rows[0]["title"] == "Read the Week 2 brief"


def test_restarting_never_seeds_twice(db_path: Path) -> None:
    """The Stage 0 checkpoint: run the app five times, get three tasks."""
    for _ in range(5):
        init_db()

    with connect() as connection:
        (count,) = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()

    assert count == 3


def test_an_emptied_table_is_seeded_again(db_path: Path) -> None:
    """The rule is "seed when empty", not "seed once, ever".

    Delete every task and restart and the examples come back - which is
    the behaviour the assignment asks for, and the reason `/reset` can be
    a two-line function.
    """
    init_db()
    with connect() as connection:
        connection.execute("DELETE FROM tasks")

    init_db()

    with connect() as connection:
        (count,) = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()
    assert count == 3


def test_done_is_stored_as_0_and_1(db_path: Path) -> None:
    """SQLite has no boolean type. Knowing what is really on disk matters."""
    init_db()

    with connect() as connection:
        flags = connection.execute("SELECT done FROM tasks ORDER BY id").fetchall()

    assert [row["done"] for row in flags] == [1, 0, 0]


def test_done_refuses_anything_that_is_not_0_or_1(db_path: Path) -> None:
    """The CHECK constraint is the database defending its own invariant."""
    init_db()

    with pytest.raises(Exception, match="CHECK constraint failed"):
        with connect() as connection:
            connection.execute("INSERT INTO tasks (title, done) VALUES ('bad', 7)")


def test_every_task_is_timestamped_on_insert(db_path: Path) -> None:
    """created_at/updated_at are stored but deliberately not exposed.

    The API contract is still exactly `{id, title, done}` - see
    test_read.py. Storing more than you publish is normal: adding a field
    to a response is a change every client has to cope with, adding a
    column is not.
    """
    init_db()

    with connect() as connection:
        row = connection.execute(
            "SELECT created_at, updated_at FROM tasks WHERE id = 1"
        ).fetchone()

    assert row["created_at"].endswith("Z")
    assert row["updated_at"] == row["created_at"]


def test_updating_restamps_updated_at_and_leaves_created_at_alone(
    db_path: Path,
) -> None:
    """Backdate the row first, so the assertion cannot depend on timing."""
    init_db()
    client = TestClient(app)
    old = "2020-01-01T00:00:00Z"
    with connect() as connection:
        connection.execute(
            "UPDATE tasks SET created_at = ?, updated_at = ? WHERE id = 1", (old, old)
        )

    client.put("/tasks/1", json={"title": "Renamed"})

    with connect() as connection:
        row = connection.execute(
            "SELECT created_at, updated_at FROM tasks WHERE id = 1"
        ).fetchone()
    assert row["created_at"] == old, "created_at is written once and never again"
    assert row["updated_at"] > old, "updated_at moves with every change"


def test_ids_are_never_reused(db_path: Path) -> None:
    """AUTOINCREMENT, not plain INTEGER PRIMARY KEY.

    Without it SQLite hands out `max(id) + 1`, so deleting the newest row
    frees its id and the next INSERT quietly inherits a deleted task's
    identity.
    """
    init_db()

    with connect() as connection:
        connection.execute("INSERT INTO tasks (title) VALUES ('First')")
        connection.execute("DELETE FROM tasks WHERE id = 4")
        connection.execute("INSERT INTO tasks (title) VALUES ('Second')")
        (new_id,) = connection.execute("SELECT MAX(id) FROM tasks").fetchone()

    assert new_id == 5
