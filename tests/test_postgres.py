"""Postgres-specific checks. Skipped entirely unless the suite is pointed at one.

Run them with:

    TEST_DATABASE_URL=postgresql://taskuser:taskpass@localhost:5432/tasks pytest

Everything here inspects the server directly rather than through the API,
which is the only way to answer questions like "is `done` really a
boolean, or is the backend quietly storing 0 and 1 and converting on the
way out?"
"""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import USING_POSTGRES

pytestmark = pytest.mark.skipif(
    not USING_POSTGRES,
    reason="needs TEST_DATABASE_URL pointing at a Postgres server",
)


def _column_types() -> dict[str, str]:
    """Ask Postgres what it actually built, not what I meant to build."""
    from app.storage.postgres import connect

    with connect() as connection:
        rows = connection.execute(
            """
            SELECT column_name, data_type
              FROM information_schema.columns
             WHERE table_name = 'tasks'
            """
        ).fetchall()
    return {row["column_name"]: row["data_type"] for row in rows}


def test_the_table_has_the_agreed_columns(client: TestClient) -> None:
    assert set(_column_types()) == {
        "id",
        "title",
        "done",
        "created_at",
        "updated_at",
    }


def test_done_is_a_real_boolean(client: TestClient) -> None:
    """The difference from SQLite, made visible.

    SQLite stores 0 and 1 in an INTEGER and the backend converts. Here the
    column is genuinely BOOLEAN - and the API's JSON is identical either
    way, which is the whole point of translating at the boundary.
    """
    assert _column_types()["done"] == "boolean"


def test_timestamps_are_timezone_aware(client: TestClient) -> None:
    """TIMESTAMPTZ, not TIMESTAMP - an instant, not a wall-clock reading."""
    types = _column_types()

    assert types["created_at"] == "timestamp with time zone"
    assert types["updated_at"] == "timestamp with time zone"


def test_id_is_an_identity_column(client: TestClient) -> None:
    """GENERATED ALWAYS means the database refuses a client-supplied id."""
    from app.storage.postgres import connect

    with connect() as connection:
        row = connection.execute(
            """
            SELECT is_identity, identity_generation
              FROM information_schema.columns
             WHERE table_name = 'tasks' AND column_name = 'id'
            """
        ).fetchone()

    assert row["is_identity"] == "YES"
    assert row["identity_generation"] == "ALWAYS"


def test_the_indexes_from_init_sql_exist(client: TestClient) -> None:
    """The stretch goal, and proof init.sql really ran."""
    from app.storage.postgres import connect

    with connect() as connection:
        rows = connection.execute(
            "SELECT indexname FROM pg_indexes WHERE tablename = 'tasks'"
        ).fetchall()

    names = {row["indexname"] for row in rows}
    assert "tasks_title_lower_idx" in names
    assert "tasks_done_idx" in names


def test_a_created_task_is_really_in_the_server(client: TestClient) -> None:
    """The Postgres counterpart of the SQLite "is it really on disk" test.

    Reads the row back on a fresh connection that the API never touched.
    """
    from app.storage.postgres import connect

    client.post("/tasks", json={"title": "Written to Postgres"})

    with connect() as connection:
        rows = connection.execute("SELECT title FROM tasks").fetchall()

    assert "Written to Postgres" in {row["title"] for row in rows}


def test_reset_restarts_the_identity_counter(client: TestClient) -> None:
    """TRUNCATE ... RESTART IDENTITY, the equivalent of SQLite's
    sqlite_sequence surgery. Without it the reseeded examples would not
    start at id 1."""
    client.post("/tasks", json={"title": "Bump the counter"})

    reseeded = client.post("/reset").json()

    assert [task["id"] for task in reseeded] == [1, 2, 3]
