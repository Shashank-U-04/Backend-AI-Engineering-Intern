"""An identity provider that lives in a dictionary.

This is the payoff for writing `IdentityProvider` down as an interface.
The route tests need a provider that signs people up, hands out tokens
and refuses bad ones - they do not need Supabase, and involving it would
make the suite slow, flaky, credential-dependent, and quietly creative
about leaving real accounts behind on a real project.

It deliberately reproduces the behaviours the routes are supposed to
handle - duplicate email, short password, wrong password, unknown token,
revoked token - because those are the paths worth testing, and against
the real provider most of them are hard to arrange on demand.

It lives in `tests/` rather than `app/`. The storage layer keeps both its
backends in `app/` on purpose, but "an insecure auth provider that
accepts made-up tokens" is not a thing that should ship in the same
package as the real one, however well commented.
"""

from itertools import count

from app.auth.errors import InvalidCredentials, InvalidToken, SignUpRejected
from app.auth.models import AuthUser, Session, SignUpResult

MIN_PASSWORD_LENGTH = 6


class FakeIdentityProvider:
    """Satisfies `IdentityProvider` without importing it.

    That is structural typing doing its job: this class inherits from
    nothing and simply has the right methods.
    """

    def __init__(self, *, confirm_emails: bool = False) -> None:
        # confirm_emails mirrors the Supabase project setting. With it on,
        # signup succeeds but hands back no session, and login fails until
        # the link is clicked - the single most confusing thing about
        # Supabase Auth the first time you meet it.
        self.confirm_emails = confirm_emails
        self._passwords: dict[str, str] = {}
        self._users: dict[str, AuthUser] = {}
        self._live_tokens: dict[str, str] = {}
        self._ids = count(1)
        self._tokens = count(1)

    # -- IdentityProvider --------------------------------------------

    def sign_up(self, email: str, password: str) -> SignUpResult:
        if email in self._passwords:
            raise SignUpRejected("User already registered")
        if len(password) < MIN_PASSWORD_LENGTH:
            raise SignUpRejected(
                f"Password should be at least {MIN_PASSWORD_LENGTH} characters"
            )

        user = AuthUser(
            id=f"user-{next(self._ids)}",
            email=email,
            created_at="2026-08-07T09:14:22.418Z",
        )
        self._passwords[email] = password
        self._users[email] = user
        return SignUpResult(user=user, email_confirmation_required=self.confirm_emails)

    def sign_in(self, email: str, password: str) -> Session:
        if self.confirm_emails or self._passwords.get(email) != password:
            raise InvalidCredentials()

        token = f"fake-access-token-{next(self._tokens)}"
        self._live_tokens[token] = email
        return Session(
            access_token=token,
            refresh_token=f"fake-refresh-token-{token}",
            expires_in=3600,
            user=self._users[email],
        )

    def sign_out(self, token: str) -> None:
        if token not in self._live_tokens:
            raise InvalidToken()
        del self._live_tokens[token]

    def verify(self, token: str) -> AuthUser:
        email = self._live_tokens.get(token)
        if email is None:
            raise InvalidToken()
        return self._users[email]

    # -- helpers for tests -------------------------------------------

    def is_live(self, token: str) -> bool:
        """Whether a token would still open a door."""
        return token in self._live_tokens
