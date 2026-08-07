"""Stage 1: the front gate - POST /auth/signup and POST /auth/login."""

from fastapi.testclient import TestClient

from tests.fakes import FakeIdentityProvider

ACCOUNT = {"email": "test@example.com", "password": "password123"}


def test_signup_returns_201_and_the_new_user(auth_client: TestClient) -> None:
    response = auth_client.post("/auth/signup", json=ACCOUNT)

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "test@example.com"
    assert body["user"]["id"]


def test_signup_never_returns_a_token(auth_client: TestClient) -> None:
    """Signing up is not signing in. The client still has to log in."""
    body = auth_client.post("/auth/signup", json=ACCOUNT).json()

    assert "access_token" not in body
    assert "password" not in str(body)


def test_signup_without_a_password_is_400(auth_client: TestClient) -> None:
    response = auth_client.post("/auth/signup", json={"email": "a@b.com"})

    assert response.status_code == 400
    assert "password" in response.json()["error"].lower()


def test_signup_with_a_blank_email_is_400(auth_client: TestClient) -> None:
    """An empty string is a missing field wearing a disguise."""
    response = auth_client.post(
        "/auth/signup", json={"email": "   ", "password": "password123"}
    )

    assert response.status_code == 400


def test_signup_with_an_empty_body_is_400(auth_client: TestClient) -> None:
    assert auth_client.post("/auth/signup", json={}).status_code == 400


def test_a_rejected_signup_forwards_the_providers_reason(
    auth_client: TestClient,
) -> None:
    """The one place a provider message is useful to the person typing."""
    response = auth_client.post(
        "/auth/signup", json={"email": "a@b.com", "password": "short"}
    )

    assert response.status_code == 400
    assert "at least 6 characters" in response.json()["error"]


def test_signing_up_twice_is_400(auth_client: TestClient) -> None:
    auth_client.post("/auth/signup", json=ACCOUNT)
    response = auth_client.post("/auth/signup", json=ACCOUNT)

    assert response.status_code == 400
    assert "already registered" in response.json()["error"]


def test_login_returns_200_with_both_tokens(auth_client: TestClient) -> None:
    auth_client.post("/auth/signup", json=ACCOUNT)

    response = auth_client.post("/auth/login", json=ACCOUNT)

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "test@example.com"


def test_login_with_the_wrong_password_is_401(auth_client: TestClient) -> None:
    auth_client.post("/auth/signup", json=ACCOUNT)

    response = auth_client.post(
        "/auth/login", json={"email": ACCOUNT["email"], "password": "wrong"}
    )

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid login credentials"}


def test_login_to_an_account_that_does_not_exist_is_identical(
    auth_client: TestClient,
) -> None:
    """Byte-identical to the wrong-password case, on purpose.

    Any difference - a different message, a different code, a measurably
    different response time - turns this endpoint into a way to ask which
    email addresses have accounts here.
    """
    auth_client.post("/auth/signup", json=ACCOUNT)

    wrong_password = auth_client.post(
        "/auth/login", json={"email": ACCOUNT["email"], "password": "wrong"}
    )
    no_such_user = auth_client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
    )

    assert wrong_password.status_code == no_such_user.status_code
    assert wrong_password.json() == no_such_user.json()


def test_login_without_credentials_is_400_not_401(auth_client: TestClient) -> None:
    """A malformed request is the client's mistake; 401 would be a lie."""
    assert auth_client.post("/auth/login", json={}).status_code == 400


def test_a_401_carries_the_www_authenticate_header(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/auth/login", json={"email": "a@b.com", "password": "wrong"}
    )

    assert response.headers["www-authenticate"] == "Bearer"


def test_login_is_refused_while_the_email_is_unconfirmed(
    auth_client: TestClient, identity: FakeIdentityProvider
) -> None:
    """Signup succeeds, login does not - the confirmation-required flow."""
    identity.confirm_emails = True

    signup = auth_client.post("/auth/signup", json=ACCOUNT)
    login = auth_client.post("/auth/login", json=ACCOUNT)

    assert signup.status_code == 201
    assert signup.json()["email_confirmation_required"] is True
    assert login.status_code == 401


def test_auth_routes_answer_503_when_supabase_is_not_configured(
    client: TestClient,
) -> None:
    """No credentials in the environment - so there is no provider at all.

    Uses the plain `client` fixture, which installs no override, so this
    exercises the real `get_provider`. 503 rather than 500 or a crash at
    boot: the feature is off, the rest of the API is fine.
    """
    response = client.post("/auth/login", json=ACCOUNT)

    assert response.status_code == 503
    assert "not configured" in response.json()["error"]


def test_with_auth_off_even_a_malformed_body_is_503(client: TestClient) -> None:
    """Documenting an ordering, so it is a decision rather than a surprise.

    FastAPI resolves dependencies before it validates the body, so with
    no provider configured the request is refused before anyone judges
    what was in it. That is the right answer - when the feature is off,
    the body is not the reason the call failed, and answering 400 would
    send the caller off to fix a request that was fine.
    """
    assert client.post("/auth/login", json={}).status_code == 503


def test_the_task_endpoints_still_work_without_auth(client: TestClient) -> None:
    """Auth being off must not take anything else down with it."""
    assert client.get("/tasks").status_code == 200
    assert client.get("/health").status_code == 200
