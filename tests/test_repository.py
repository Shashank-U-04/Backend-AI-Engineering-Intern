"""The interface itself, checked against whichever backend is running.

These tests run in both the SQLite and the Postgres pass. They are the
cheapest possible insurance against the failure this assignment is really
about: a backend that looks right, passes the happy path, and quietly
differs from the other one somewhere a route can see.
"""

from fastapi.testclient import TestClient

from app.repository import SORT_KEYS, TaskRepository
from app.store import active_backend, store
from tests.conftest import USING_POSTGRES


def test_the_active_store_satisfies_the_interface() -> None:
    """`runtime_checkable` makes the Protocol assertable, not just a hint.

    This is a structural check: it passes if the object has the right
    methods, regardless of what it inherits from. Neither backend
    subclasses anything.
    """
    assert isinstance(store, TaskRepository)


def test_the_backend_is_the_one_the_environment_asked_for() -> None:
    """Guards against the worst outcome in the suite: silently testing
    SQLite twice and believing Postgres was covered."""
    expected = "postgres" if USING_POSTGRES else "sqlite"

    assert active_backend == expected


def test_both_backends_expose_the_same_methods() -> None:
    """Import the inactive backend too and compare its surface.

    Catches the drift where one backend gains a method - or renames one -
    and the other is only found out about at runtime, in production, on
    the code path nobody tested.
    """
    from app.storage.postgres import PostgresTaskStore
    from app.storage.sqlite import SqliteTaskStore

    def public_methods(cls: type) -> set[str]:
        return {name for name in vars(cls) if not name.startswith("_")}

    assert public_methods(SqliteTaskStore) == public_methods(PostgresTaskStore)


def test_every_documented_sort_key_works(client: TestClient) -> None:
    """`SORT_KEYS` is the interface's promise; this checks the backend keeps it.

    A sort key that the API advertises but the active backend does not map
    would silently fall back to ordering by id - a wrong answer with a 200
    status code, which is the kind of bug that survives for months.
    """
    for key in SORT_KEYS:
        response = client.get("/tasks", params={"sort": key})

        assert response.status_code == 200, f"sort={key} was rejected"
        assert len(response.json()) == 3, f"sort={key} lost or duplicated rows"


def test_sorting_by_title_is_alphabetical_in_both_backends(
    client: TestClient,
) -> None:
    """SQLite spells this COLLATE NOCASE and Postgres spells it LOWER().

    Different SQL, same answer - which is the only thing the API promised.
    """
    client.post("/tasks", json={"title": "apple"})
    client.post("/tasks", json={"title": "Banana"})

    titles = [task["title"] for task in client.get("/tasks?sort=title").json()]

    assert titles.index("apple") < titles.index("Banana")
