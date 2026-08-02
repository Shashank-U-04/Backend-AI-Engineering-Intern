"""Stage 3 - creating tasks, and refusing bad ones."""

import pytest
from fastapi.testclient import TestClient


def test_create_returns_201_and_the_new_task(client: TestClient) -> None:
    # Act
    response = client.post("/tasks", json={"title": "Buy milk"})

    # Assert
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Buy milk"
    assert body["done"] is False
    assert body["id"] == 4


def test_created_task_appears_in_the_list(client: TestClient) -> None:
    client.post("/tasks", json={"title": "Buy milk"})

    titles = [task["title"] for task in client.get("/tasks").json()]
    assert "Buy milk" in titles


def test_the_server_owns_id_and_done(client: TestClient) -> None:
    """A client cannot smuggle in its own id or pre-completed state."""
    response = client.post("/tasks", json={"title": "Sneaky", "id": 999, "done": True})

    body = response.json()
    assert body["id"] == 4
    assert body["done"] is False


def test_title_is_trimmed(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": "  Buy milk  "})

    assert response.json()["title"] == "Buy milk"


@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        ({}, "title missing entirely"),
        ({"title": ""}, "title empty"),
        ({"title": "   "}, "title is only whitespace"),
        ({"title": 42}, "title is not a string"),
        ({"title": "x" * 201}, "title too long"),
    ],
)
def test_invalid_body_returns_400(
    client: TestClient, payload: dict, reason: str
) -> None:
    response = client.post("/tasks", json=payload)

    assert response.status_code == 400, reason
    assert "error" in response.json()


def test_a_title_full_of_sql_is_stored_not_executed(client: TestClient) -> None:
    """The reason every value goes in as a bound `?` parameter.

    If the store built its SQL with string formatting, this title would
    end the INSERT statement and run a second one.
    """
    attack = "'); DROP TABLE tasks; --"

    created = client.post("/tasks", json={"title": attack})

    assert created.status_code == 201
    assert created.json()["title"] == attack
    assert len(client.get("/tasks").json()) == 4, "the table is still standing"


def test_ids_do_not_get_reused_after_a_delete(client: TestClient) -> None:
    """Deleting the newest task must not free its id for the next one.

    Reusing id 4 would make a brand new task inherit the identity of a
    deleted one - anything that cached the old task would silently see
    the wrong row.
    """
    created = client.post("/tasks", json={"title": "First"}).json()
    client.delete(f"/tasks/{created['id']}")

    recreated = client.post("/tasks", json={"title": "Second"}).json()
    assert recreated["id"] != created["id"]
