"""Stage 2: the public door, and the shape of a credential.

These tests are about the *shape* of the Authorization header, not the
value inside it. Every one of them would still pass against a server that
verified nothing - which is exactly why they are not the whole story, and
why `test_token_verification.py` exists.

The token used here is deliberately made up. After Stage 3 that means
these requests get as far as the verifier and are then refused, so the
assertions moved from "200 with a note" to "401 because the token is not
real" - the same six malformed headers, now failing one step later.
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


def test_a_well_formed_header_gets_past_the_parser_and_is_then_refused(
    auth_client: TestClient,
) -> None:
    """The two failures are different, and the messages say which is which.

    "Access token required" means the request never carried a credential.
    "Invalid or expired token" means it carried one and it was worthless.
    Collapsing both into one message would make a client debugging their
    integration unable to tell a missing header from a stale token.
    """
    response = auth_client.get("/protected/profile", headers=BEARER)

    assert response.status_code == 401
    assert response.json() == {"error": "Invalid or expired token"}


def test_a_lowercase_bearer_is_parsed_the_same_way(auth_client: TestClient) -> None:
    """RFC 9110 makes the scheme case-insensitive. Real clients vary.

    Reaching "invalid token" rather than "token required" is the proof
    that the header parsed - it is the later of the two failures.
    """
    response = auth_client.get(
        "/protected/profile", headers={"Authorization": "bearer some-token-value"}
    )

    assert response.json() == {"error": "Invalid or expired token"}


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
