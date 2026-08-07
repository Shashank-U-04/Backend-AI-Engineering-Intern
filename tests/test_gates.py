"""Stage 2: the public door, and a protected one that checks the header.

These tests are about the *shape* of the credential, not its value.
Whether the token is real is Stage 3's question - everything here would
pass against a server that verified nothing, which is precisely why
Stage 3 exists.
"""

from fastapi.testclient import TestClient

BEARER = {"Authorization": "Bearer some-token-value"}


def test_public_info_needs_no_token(auth_client: TestClient) -> None:
    response = auth_client.get("/public/info")

    assert response.status_code == 200
    assert response.json() == {"message": "Welcome stranger! This info is public."}


def test_public_info_ignores_a_token_it_was_given_anyway(
    auth_client: TestClient,
) -> None:
    """A public route stays public. It must not start caring about tokens."""
    with_token = auth_client.get("/public/info", headers=BEARER)
    without = auth_client.get("/public/info")

    assert with_token.json() == without.json()


def test_profile_without_a_header_is_401(auth_client: TestClient) -> None:
    response = auth_client.get("/protected/profile")

    assert response.status_code == 401
    assert response.json() == {"error": "Access token required"}


def test_profile_with_a_token_shaped_header_gets_past_the_parser(
    auth_client: TestClient,
) -> None:
    response = auth_client.get("/protected/profile", headers=BEARER)

    assert response.status_code == 200
    # ...and this is the hole Stage 3 closes: nothing checked the value.
    assert response.json()["token_verified"] is False


def test_a_lowercase_bearer_is_accepted(auth_client: TestClient) -> None:
    """RFC 9110 makes the scheme case-insensitive. Real clients vary."""
    response = auth_client.get(
        "/protected/profile", headers={"Authorization": "bearer some-token-value"}
    )

    assert response.status_code == 200


def test_malformed_authorization_headers_are_all_401(auth_client: TestClient) -> None:
    """Six ways to get it wrong, one answer to all of them."""
    malformed = [
        "",  # present but empty
        "some-token-value",  # no scheme at all
        "Bearer",  # scheme with no token
        "Bearer    ",  # scheme with whitespace pretending to be a token
        "Basic dXNlcjpwYXNz",  # the wrong scheme entirely
        "Token some-token-value",  # a plausible-looking wrong scheme
    ]

    for header in malformed:
        response = auth_client.get(
            "/protected/profile", headers={"Authorization": header}
        )

        assert response.status_code == 401, header
        assert response.json() == {"error": "Access token required"}, header


def test_the_401_says_how_to_authenticate(auth_client: TestClient) -> None:
    response = auth_client.get("/protected/profile")

    assert response.headers["www-authenticate"] == "Bearer"
