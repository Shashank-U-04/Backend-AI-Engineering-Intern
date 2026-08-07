"""Stage 3: the guard inspects the pass.

The full round trip, against the fake provider: sign up, log in, take the
token that came back, and open the door with it. Then the failures that
matter - a tampered token, a token that was never issued, somebody else's
session after it was ended.
"""

from fastapi.testclient import TestClient

from tests.fakes import FakeIdentityProvider

ACCOUNT = {"email": "test@example.com", "password": "password123"}


def token_for(client: TestClient, account: dict[str, str] = ACCOUNT) -> str:
    """Sign up, log in, hand back the access token - the client's whole job."""
    client.post("/auth/signup", json=account)
    return client.post("/auth/login", json=account).json()["access_token"]


def test_a_real_token_opens_the_door(auth_client: TestClient) -> None:
    token = token_for(auth_client)

    response = auth_client.get(
        "/protected/profile", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "test@example.com"
    assert body["id"]
    assert body["created_at"]


def test_the_profile_is_the_tokens_owner_not_a_parameter(
    auth_client: TestClient,
) -> None:
    """Two accounts, two tokens, each one seeing only itself.

    There is no user id in the URL to get wrong, which is the strongest
    version of this guarantee: the endpoint cannot be pointed at somebody
    else because it takes no aim.
    """
    first = token_for(auth_client, {"email": "first@example.com", "password": "password123"})
    second = token_for(auth_client, {"email": "second@example.com", "password": "password123"})

    def email_for(token: str) -> str:
        return auth_client.get(
            "/protected/profile", headers={"Authorization": f"Bearer {token}"}
        ).json()["email"]

    assert email_for(first) == "first@example.com"
    assert email_for(second) == "second@example.com"


def test_one_altered_character_is_rejected(auth_client: TestClient) -> None:
    """The assignment's own check, and the whole point of a signature."""
    token = token_for(auth_client)
    tampered = token[:-1] + ("x" if token[-1] != "x" else "y")

    response = auth_client.get(
        "/protected/profile", headers={"Authorization": f"Bearer {tampered}"}
    )

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid or expired token"}


def test_an_invented_token_is_rejected(auth_client: TestClient) -> None:
    response = auth_client.get(
        "/protected/profile", headers={"Authorization": "Bearer not-a-real-token"}
    )

    assert response.status_code == 401


def test_the_profile_never_carries_the_token_back(auth_client: TestClient) -> None:
    """Responses get logged, cached and screenshotted. Tokens should not."""
    token = token_for(auth_client)

    response = auth_client.get(
        "/protected/profile", headers={"Authorization": f"Bearer {token}"}
    )

    assert token not in response.text


def test_the_profile_publishes_three_fields_and_no_more(
    auth_client: TestClient,
) -> None:
    token = token_for(auth_client)

    body = auth_client.get(
        "/protected/profile", headers={"Authorization": f"Bearer {token}"}
    ).json()

    assert set(body) == {"id", "email", "created_at"}


def test_a_revoked_token_stops_working_immediately(
    auth_client: TestClient, identity: FakeIdentityProvider
) -> None:
    """Why verification is a question to the provider, not a local check.

    Checking the signature here would be faster and would keep saying yes
    to this token until it expired on its own. Asking Supabase is what
    makes ending a session take effect now rather than in an hour.
    """
    token = token_for(auth_client)
    identity.sign_out(token)

    response = auth_client.get(
        "/protected/profile", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


def test_the_public_route_is_unaffected_by_any_of_this(
    auth_client: TestClient,
) -> None:
    """The control: a 401 next door must not mean the server is down."""
    assert auth_client.get("/public/info").status_code == 200
