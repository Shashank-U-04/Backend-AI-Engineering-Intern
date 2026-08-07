"""Stage 5: the padlock, asserted rather than screenshotted.

A screenshot proves Swagger UI looked right on the day it was taken.
These tests check the thing Swagger UI is *drawing* - the security block
in the OpenAPI document - so the padlock cannot quietly disappear from a
route without the suite going red.

The interesting assertion is the last one: that the public endpoints have
no security requirement. A spec that locks everything is as wrong as one
that locks nothing, and it is the failure nobody notices, because
over-documenting a lock breaks no request.
"""

from fastapi.testclient import TestClient

SCHEME = "SupabaseJWT"

PROTECTED = [
    ("/protected/profile", "get"),
    ("/protected/dashboard", "get"),
    ("/auth/logout", "post"),
]

OPEN = [
    ("/public/info", "get"),
    ("/auth/signup", "post"),
    ("/auth/login", "post"),
    ("/tasks", "get"),
    ("/health", "get"),
]


def spec(client: TestClient) -> dict:
    return client.get("/openapi.json").json()


def test_the_bearer_scheme_is_declared(client: TestClient) -> None:
    """This block is what puts the Authorize button on the page."""
    schemes = spec(client)["components"]["securitySchemes"]

    assert schemes[SCHEME]["type"] == "http"
    assert schemes[SCHEME]["scheme"] == "bearer"


def test_every_protected_operation_requires_the_scheme(client: TestClient) -> None:
    paths = spec(client)["paths"]

    for path, method in PROTECTED:
        security = paths[path][method]["security"]

        assert security == [{SCHEME: []}], path


def test_no_open_operation_requires_a_token(client: TestClient) -> None:
    """Including login itself - you cannot need a token to get a token."""
    paths = spec(client)["paths"]

    for path, method in OPEN:
        assert "security" not in paths[path][method], path


def test_protected_operations_document_their_401(client: TestClient) -> None:
    paths = spec(client)["paths"]

    for path, method in PROTECTED:
        responses = paths[path][method]["responses"]

        assert "401" in responses, path


def test_swagger_ui_is_served(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200


def test_the_tags_explain_which_doors_are_locked(client: TestClient) -> None:
    tags = {tag["name"]: tag["description"] for tag in spec(client)["tags"]}

    assert "protected" in tags
    assert "Bearer" in tags["protected"]
