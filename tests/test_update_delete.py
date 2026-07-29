"""Stage 4 - updating and deleting, plus the full CRUD round trip."""

import pytest
from fastapi.testclient import TestClient


def test_update_changes_the_title(client: TestClient) -> None:
    response = client.put("/tasks/2", json={"title": "Buy oat milk"})

    assert response.status_code == 200
    assert response.json() == {"id": 2, "title": "Buy oat milk", "done": False}


def test_update_can_flip_done_without_resending_the_title(client: TestClient) -> None:
    response = client.put("/tasks/2", json={"done": True})

    assert response.status_code == 200
    assert response.json()["done"] is True
    assert response.json()["title"] == "Build the CRUD API"


def test_update_unknown_id_returns_404(client: TestClient) -> None:
    response = client.put("/tasks/99", json={"done": True})

    assert response.status_code == 404
    assert response.json() == {"error": "Task 99 not found"}


@pytest.mark.parametrize(
    ("payload", "reason"),
    [
        ({}, "neither field supplied"),
        ({"title": ""}, "title empty"),
        ({"title": "   "}, "title only whitespace"),
        ({"done": "maybe"}, "done is not a boolean"),
    ],
)
def test_update_with_invalid_body_returns_400(
    client: TestClient, payload: dict, reason: str
) -> None:
    response = client.put("/tasks/1", json=payload)

    assert response.status_code == 400, reason
    assert "error" in response.json()


def test_delete_returns_204_with_an_empty_body(client: TestClient) -> None:
    response = client.delete("/tasks/1")

    assert response.status_code == 204
    assert response.content == b""


def test_deleted_task_is_gone(client: TestClient) -> None:
    client.delete("/tasks/1")

    assert client.get("/tasks/1").status_code == 404
    assert len(client.get("/tasks").json()) == 2


def test_delete_unknown_id_returns_404(client: TestClient) -> None:
    response = client.delete("/tasks/99")

    assert response.status_code == 404
    assert response.json() == {"error": "Task 99 not found"}


def test_full_crud_cycle(client: TestClient) -> None:
    """The Stage 4 checkpoint, as a test: create, update, done, delete."""
    created = client.post("/tasks", json={"title": "Buy milk"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    renamed = client.put(f"/tasks/{task_id}", json={"title": "Buy oat milk"})
    assert renamed.status_code == 200

    finished = client.put(f"/tasks/{task_id}", json={"done": True})
    assert finished.status_code == 200
    assert finished.json()["done"] is True

    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404
