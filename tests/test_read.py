"""Stage 2 - reading the list and single tasks."""

from fastapi.testclient import TestClient


def test_list_returns_the_three_seed_tasks(client: TestClient) -> None:
    response = client.get("/tasks")

    assert response.status_code == 200
    tasks = response.json()
    assert len(tasks) == 3
    assert [task["id"] for task in tasks] == [1, 2, 3]


def test_every_task_has_the_agreed_shape(client: TestClient) -> None:
    task = client.get("/tasks").json()[0]

    assert set(task) == {"id", "title", "done"}
    assert isinstance(task["id"], int)
    assert isinstance(task["title"], str)
    assert isinstance(task["done"], bool)


def test_get_single_task_returns_it(client: TestClient) -> None:
    response = client.get("/tasks/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_unknown_id_returns_404_with_a_json_error(client: TestClient) -> None:
    response = client.get("/tasks/99")

    assert response.status_code == 404
    assert response.json() == {"error": "Task 99 not found"}


def test_non_numeric_id_is_rejected_as_400(client: TestClient) -> None:
    """FastAPI would say 422; this API promises 400 for bad input."""
    response = client.get("/tasks/abc")

    assert response.status_code == 400
    assert "error" in response.json()
