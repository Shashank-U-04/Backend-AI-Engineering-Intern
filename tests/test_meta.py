"""The front door: what this API is, and whether it is alive."""

from fastapi.testclient import TestClient


def test_root_describes_the_api(client: TestClient) -> None:
    # Act
    response = client.get("/")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "name": "Task API",
        "version": "1.1",
        "endpoints": ["/tasks", "/auth", "/public/info", "/protected/profile"],
    }


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_swagger_ui_is_served(client: TestClient) -> None:
    """Stage 5's whole point: /docs must actually exist."""
    assert client.get("/docs").status_code == 200


def test_openapi_lists_every_endpoint(client: TestClient) -> None:
    """An exact set, deliberately. A new route has to be added here too.

    Which is the test doing its job: publishing an endpoint is a
    decision, and this makes it one somebody had to write down.
    """
    paths = client.get("/openapi.json").json()["paths"]

    assert set(paths) == {
        "/",
        "/health",
        "/tasks",
        "/tasks/{task_id}",
        "/stats",
        "/reset",
        "/auth/signup",
        "/auth/login",
        "/auth/logout",
        "/public/info",
        "/protected/profile",
        "/protected/dashboard",
    }
    assert set(paths["/tasks/{task_id}"]) == {"get", "put", "delete"}


def test_unknown_route_uses_the_error_envelope(client: TestClient) -> None:
    """Even routing errors speak {"error": ...}, not {"detail": ...}."""
    response = client.get("/no-such-route")

    assert response.status_code == 404
    assert "error" in response.json()
