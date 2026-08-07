"""Stage 4: one guard, reused - and logging out for real.

The checkpoint the assignment asks for is the second protected route:
`/protected/dashboard` contains no security code at all and is still
impossible to reach without a verified token. These tests run the same
battery of bad credentials against both endpoints to show the guard is
the thing doing the work, not a coincidence repeated twice.
"""

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeIdentityProvider

ACCOUNT = {"email": "test@example.com", "password": "password123"}

PROTECTED = ["/protected/profile", "/protected/dashboard"]


def token_for(client: TestClient) -> str:
    client.post("/auth/signup", json=ACCOUNT)
    return client.post("/auth/login", json=ACCOUNT).json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# -- the guard, applied twice ----------------------------------------


@pytest.mark.parametrize("path", PROTECTED)
def test_every_protected_route_refuses_a_missing_token(
    auth_client: TestClient, path: str
) -> None:
    response = auth_client.get(path)

    assert response.status_code == 401
    assert response.json() == {"error": "Access token required"}


@pytest.mark.parametrize("path", PROTECTED)
def test_every_protected_route_refuses_an_invalid_token(
    auth_client: TestClient, path: str
) -> None:
    response = auth_client.get(path, headers=auth("not-a-real-token"))

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid or expired token"}


@pytest.mark.parametrize("path", PROTECTED)
@pytest.mark.parametrize(
    "header", ["", "Bearer", "Bearer   ", "Basic dXNlcjpwYXNz", "token abc"]
)
def test_every_protected_route_refuses_a_malformed_header(
    auth_client: TestClient, path: str, header: str
) -> None:
    """The same five malformed headers, against both doors, one answer."""
    response = auth_client.get(path, headers={"Authorization": header})

    assert response.status_code == 401
    assert response.json() == {"error": "Access token required"}


@pytest.mark.parametrize("path", PROTECTED)
def test_every_protected_route_admits_a_valid_token(
    auth_client: TestClient, path: str
) -> None:
    token = token_for(auth_client)

    assert auth_client.get(path, headers=auth(token)).status_code == 200


def test_the_dashboard_knows_who_it_is_talking_to(auth_client: TestClient) -> None:
    """The dependency returns the user; the route did not have to ask."""
    token = token_for(auth_client)

    body = auth_client.get("/protected/dashboard", headers=auth(token)).json()

    assert body["message"] == "Welcome back, test@example.com."
    assert body["user_id"]


# -- logout ----------------------------------------------------------


def test_logout_returns_204_with_no_body(auth_client: TestClient) -> None:
    token = token_for(auth_client)

    response = auth_client.post("/auth/logout", headers=auth(token))

    assert response.status_code == 204
    assert response.content == b""


def test_logout_actually_revokes_the_token(
    auth_client: TestClient, identity: FakeIdentityProvider
) -> None:
    """The whole point. A logout the server does not honour is theatre."""
    token = token_for(auth_client)
    assert identity.is_live(token)

    auth_client.post("/auth/logout", headers=auth(token))

    assert not identity.is_live(token)
    assert auth_client.get("/protected/profile", headers=auth(token)).status_code == 401


def test_logout_is_itself_protected(auth_client: TestClient) -> None:
    """Otherwise it is an endpoint for signing other people out."""
    assert auth_client.post("/auth/logout").status_code == 401
    assert (
        auth_client.post("/auth/logout", headers=auth("someone-elses")).status_code
        == 401
    )


def test_logging_out_twice_is_401_the_second_time(auth_client: TestClient) -> None:
    """The token stopped existing. Presenting it again is presenting nothing."""
    token = token_for(auth_client)

    first = auth_client.post("/auth/logout", headers=auth(token))
    second = auth_client.post("/auth/logout", headers=auth(token))

    assert first.status_code == 204
    assert second.status_code == 401


def test_logging_out_does_not_touch_anybody_elses_session(
    auth_client: TestClient,
) -> None:
    other = {"email": "other@example.com", "password": "password123"}
    auth_client.post("/auth/signup", json=other)
    other_token = auth_client.post("/auth/login", json=other).json()["access_token"]
    mine = token_for(auth_client)

    auth_client.post("/auth/logout", headers=auth(mine))

    assert (
        auth_client.get("/protected/profile", headers=auth(other_token)).status_code
        == 200
    )


def test_the_public_route_never_needed_any_of_this(auth_client: TestClient) -> None:
    assert auth_client.get("/public/info").status_code == 200
