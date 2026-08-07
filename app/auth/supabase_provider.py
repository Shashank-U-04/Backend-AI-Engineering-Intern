"""The Supabase implementation of `IdentityProvider`.

This is the only file in the project that knows Supabase exists. It is a
translation layer and nothing else: SDK objects in, this project's models
out; SDK exceptions in, this project's exceptions out.

Keeping that boundary sharp buys two things. Swapping Auth0 in later
means writing a sibling of this file and changing the one line in
`identity.py` that picks a provider. And the whole thing is testable
without a network, because it holds a reference to *an* auth client
rather than reaching for a global one - hand it a stub and every
translation path can be exercised offline. `tests/test_supabase_provider.py`
does exactly that.
"""

import logging
from datetime import datetime
from typing import Any

from app.auth.errors import (
    InvalidCredentials,
    InvalidToken,
    ProviderUnreachable,
    SignUpRejected,
)
from app.auth.models import AuthUser, Session, SignUpResult

logger = logging.getLogger("app")


def _sdk_auth_errors() -> tuple[type[BaseException], ...]:
    """The SDK's own exception types, imported lazily.

    Lazily so that importing this module does not hard-require the
    Supabase package - and inside a `try` so a version that renames them
    degrades to "everything is an unreachable provider" instead of
    failing at import time.
    """
    try:
        from supabase_auth.errors import AuthError as SdkAuthError

        return (SdkAuthError,)
    except ImportError:  # pragma: no cover - only when the SDK is absent
        return ()


def _timestamp(value: Any) -> str | None:
    """Render Supabase's `created_at` as a string the JSON can carry."""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value) if value else None


def _to_user(user: Any) -> AuthUser:
    """Narrow an SDK user object down to the three fields we publish."""
    return AuthUser(
        id=str(user.id),
        email=user.email,
        created_at=_timestamp(getattr(user, "created_at", None)),
    )


class SupabaseIdentityProvider:
    """Wraps the SDK's auth client and speaks this project's language.

    Takes the auth client rather than the whole Supabase client, because
    that is all it uses - and a dependency you can describe in one line
    is a dependency you can fake in one line.
    """

    def __init__(self, auth: Any) -> None:
        self._auth = auth

    # -- registration ------------------------------------------------

    def sign_up(self, email: str, password: str) -> SignUpResult:
        """Create an account, or explain why Supabase would not."""
        try:
            response = self._auth.sign_up({"email": email, "password": password})
        except _sdk_auth_errors() as error:
            # The one place a provider message is forwarded: "Password
            # should be at least 6 characters" is useful advice, and
            # reveals nothing about other accounts.
            raise SignUpRejected(str(getattr(error, "message", error))) from error
        except Exception as error:
            raise self._unreachable(error) from error

        if response.user is None:
            raise SignUpRejected()

        # No session on a successful signup means the project requires
        # email confirmation - the account exists but cannot log in yet.
        # Worth telling the client, because the alternative is a 201
        # followed by an inexplicable 401.
        return SignUpResult(
            user=_to_user(response.user),
            email_confirmation_required=response.session is None,
        )

    # -- login and logout --------------------------------------------

    def sign_in(self, email: str, password: str) -> Session:
        """Exchange credentials for a JWT, or refuse without saying why."""
        try:
            response = self._auth.sign_in_with_password(
                {"email": email, "password": password}
            )
        except _sdk_auth_errors() as error:
            # Every auth-level failure collapses to one message: wrong
            # password, unknown address and unconfirmed account are
            # indistinguishable from the outside, which is deliberate.
            raise InvalidCredentials() from error
        except Exception as error:
            raise self._unreachable(error) from error

        if response.session is None or response.user is None:
            raise InvalidCredentials()

        session = response.session
        return Session(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            token_type=getattr(session, "token_type", "bearer") or "bearer",
            expires_in=getattr(session, "expires_in", None),
            user=_to_user(response.user),
        )

    def sign_out(self, token: str) -> None:
        """Revoke the session behind this token, server side.

        `auth.admin.sign_out(jwt)` rather than `auth.sign_out()`: the
        latter ends whatever session the *client object* is holding, and
        this client deliberately holds none. Passing the token explicitly
        is the only version that is correct on a stateless server, where
        the client object is shared by every user at once.

        This matters more than it looks. Without it, "log out" would mean
        "the browser threw its copy away" while the token itself stayed
        valid until it expired - and anyone who had already copied it
        would still be inside.
        """
        try:
            self._auth.admin.sign_out(token)
        except _sdk_auth_errors() as error:
            raise InvalidToken() from error
        except Exception as error:
            raise self._unreachable(error) from error

    # -- verification ------------------------------------------------

    def verify(self, token: str) -> AuthUser:
        """Ask Supabase who this token belongs to.

        The signature could be checked locally with the project's public
        key, which would save a round trip - but local verification only
        proves the token was *issued*, never that it is still wanted.
        Asking the provider is what makes logout and account deletion
        take effect immediately, and correctness beats a saved hop until
        there is a measurement saying otherwise.
        """
        try:
            response = self._auth.get_user(token)
        except _sdk_auth_errors() as error:
            raise InvalidToken() from error
        except Exception as error:
            raise self._unreachable(error) from error

        if response is None or response.user is None:
            raise InvalidToken()

        return _to_user(response.user)

    # -- failures that are not the caller's fault --------------------

    def _unreachable(self, error: Exception) -> ProviderUnreachable:
        """Log the real reason, return the one the client is told.

        A timeout or a DNS failure is an operations problem, not a
        credentials problem, and the client learns nothing useful from
        the details - so they go to the log instead of the response.
        """
        logger.warning("Supabase call failed: %s: %s", type(error).__name__, error)
        return ProviderUnreachable()
