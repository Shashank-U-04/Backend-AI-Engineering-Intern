"""The Supabase translation layer, tested without Supabase.

`SupabaseIdentityProvider` holds a reference to an auth client rather
than reaching for a global one, which means a stub with four methods is
enough to exercise every path through it - including the failures that
are hard to arrange against a real project on demand: a timeout, a
malformed response, a signup that returns no user.

What is being tested here is *translation*, and it is worth being
precise about that. Whether Supabase issues valid JWTs is Supabase's
problem. Whether this file turns their exception into the right status
code, and their user object into the three fields we publish, is mine.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from supabase_auth.errors import AuthApiError

from app.auth.errors import (
    InvalidCredentials,
    InvalidToken,
    ProviderUnreachable,
    SignUpRejected,
)
from app.auth.supabase_provider import SupabaseIdentityProvider

SDK_USER = SimpleNamespace(
    id="0f1c2d3e-4a5b-6c7d-8e9f-0a1b2c3d4e5f",
    email="test@example.com",
    created_at=datetime(2026, 8, 7, 9, 14, 22, tzinfo=UTC),
    # Everything below is real SDK surface that must NOT reach a client.
    app_metadata={"provider": "email"},
    user_metadata={"secret_note": "internal"},
    role="authenticated",
)

SDK_SESSION = SimpleNamespace(
    access_token="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.header.signature",
    refresh_token="v1-refresh-token",
    token_type="bearer",
    expires_in=3600,
)


class StubAuth:
    """Four methods and a plan for what each one should do."""

    def __init__(self, **behaviour: object) -> None:
        self._behaviour = behaviour
        self.calls: list[tuple[str, object]] = []
        self.admin = SimpleNamespace(sign_out=self._sign_out)

    def _answer(self, name: str, argument: object) -> object:
        self.calls.append((name, argument))
        outcome = self._behaviour[name]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def sign_up(self, credentials: object) -> object:
        return self._answer("sign_up", credentials)

    def sign_in_with_password(self, credentials: object) -> object:
        return self._answer("sign_in_with_password", credentials)

    def get_user(self, jwt: str) -> object:
        return self._answer("get_user", jwt)

    def _sign_out(self, jwt: str) -> object:
        return self._answer("sign_out", jwt)


def api_error(message: str, status: int = 400, code: str = "invalid") -> AuthApiError:
    """The SDK's own exception type, as the real client would raise it."""
    return AuthApiError(message, status, code)


# -- sign up ---------------------------------------------------------


def test_sign_up_returns_the_three_published_fields() -> None:
    auth = StubAuth(sign_up=SimpleNamespace(user=SDK_USER, session=SDK_SESSION))

    result = SupabaseIdentityProvider(auth).sign_up("test@example.com", "password123")

    assert result.user.id == SDK_USER.id
    assert result.user.email == "test@example.com"
    assert result.user.created_at == "2026-08-07T09:14:22+00:00"


def test_sign_up_does_not_leak_the_rest_of_the_sdk_user() -> None:
    """A response is a decision about what to publish, not a passthrough."""
    auth = StubAuth(sign_up=SimpleNamespace(user=SDK_USER, session=SDK_SESSION))

    result = SupabaseIdentityProvider(auth).sign_up("test@example.com", "password123")

    assert set(result.user.model_dump()) == {"id", "email", "created_at"}
    assert "secret_note" not in result.model_dump_json()


def test_no_session_means_the_project_wants_the_email_confirmed() -> None:
    auth = StubAuth(sign_up=SimpleNamespace(user=SDK_USER, session=None))

    result = SupabaseIdentityProvider(auth).sign_up("test@example.com", "password123")

    assert result.email_confirmation_required is True


def test_a_refused_sign_up_keeps_the_providers_wording() -> None:
    auth = StubAuth(sign_up=api_error("Password should be at least 6 characters"))

    with pytest.raises(SignUpRejected) as raised:
        SupabaseIdentityProvider(auth).sign_up("test@example.com", "short")

    assert "at least 6 characters" in raised.value.message


def test_a_sign_up_that_returns_no_user_is_a_failure_not_a_crash() -> None:
    """Defensive: the SDK types this as Optional, so it must be handled."""
    auth = StubAuth(sign_up=SimpleNamespace(user=None, session=None))

    with pytest.raises(SignUpRejected):
        SupabaseIdentityProvider(auth).sign_up("test@example.com", "password123")


# -- log in ----------------------------------------------------------


def test_sign_in_returns_both_tokens() -> None:
    auth = StubAuth(
        sign_in_with_password=SimpleNamespace(user=SDK_USER, session=SDK_SESSION)
    )

    session = SupabaseIdentityProvider(auth).sign_in("test@example.com", "password123")

    assert session.access_token == SDK_SESSION.access_token
    assert session.refresh_token == "v1-refresh-token"
    assert session.expires_in == 3600
    assert session.user.email == "test@example.com"


def test_any_auth_error_on_login_becomes_one_message() -> None:
    """Whatever Supabase says, the client is told the same thing."""
    for message in ("Invalid login credentials", "Email not confirmed"):
        auth = StubAuth(sign_in_with_password=api_error(message))

        with pytest.raises(InvalidCredentials) as raised:
            SupabaseIdentityProvider(auth).sign_in("test@example.com", "wrong")

        assert raised.value.message == "Invalid login credentials"


def test_a_login_with_no_session_is_refused() -> None:
    auth = StubAuth(sign_in_with_password=SimpleNamespace(user=SDK_USER, session=None))

    with pytest.raises(InvalidCredentials):
        SupabaseIdentityProvider(auth).sign_in("test@example.com", "password123")


# -- verify ----------------------------------------------------------


def test_verify_passes_the_token_through_to_supabase() -> None:
    auth = StubAuth(get_user=SimpleNamespace(user=SDK_USER))

    user = SupabaseIdentityProvider(auth).verify("a-jwt")

    assert user.id == SDK_USER.id
    assert auth.calls == [("get_user", "a-jwt")]


def test_a_rejected_token_becomes_invalid_token() -> None:
    auth = StubAuth(get_user=api_error("invalid JWT", status=401))

    with pytest.raises(InvalidToken):
        SupabaseIdentityProvider(auth).verify("tampered")


def test_a_none_response_is_also_an_invalid_token() -> None:
    """The SDK returns Optional[UserResponse]; None must not become a 500."""
    auth = StubAuth(get_user=None)

    with pytest.raises(InvalidToken):
        SupabaseIdentityProvider(auth).verify("nobody")


# -- sign out --------------------------------------------------------


def test_sign_out_revokes_the_token_it_was_given() -> None:
    """Not the client's own session - this client deliberately has none."""
    auth = StubAuth(sign_out=None)

    SupabaseIdentityProvider(auth).sign_out("a-jwt")

    assert auth.calls == [("sign_out", "a-jwt")]


def test_signing_out_an_unknown_token_is_an_invalid_token() -> None:
    auth = StubAuth(sign_out=api_error("Session not found", status=404))

    with pytest.raises(InvalidToken):
        SupabaseIdentityProvider(auth).sign_out("stale")


# -- the provider itself failing -------------------------------------


def test_a_network_failure_is_a_bad_gateway_not_a_401() -> None:
    """The caller's token may be perfect. The upstream is what broke."""
    auth = StubAuth(get_user=TimeoutError("timed out"))

    with pytest.raises(ProviderUnreachable) as raised:
        SupabaseIdentityProvider(auth).verify("a-jwt")

    assert raised.value.status_code == 502


def test_the_reason_a_call_failed_is_not_handed_to_the_client() -> None:
    """Hostnames and stack details go to the log, not the response body."""
    auth = StubAuth(
        sign_in_with_password=ConnectionError("db.abcdefgh.supabase.co refused")
    )

    with pytest.raises(ProviderUnreachable) as raised:
        SupabaseIdentityProvider(auth).sign_in("test@example.com", "password123")

    assert "supabase.co" not in raised.value.message
