"""The contract an identity provider has to satisfy.

The same idea as `app/repository.py`, applied to a different kind of
dependency. Note what is absent: no JWT, no signing key, no HTTP status,
no Supabase. A caller cannot tell from this interface whether identities
live in Supabase, Auth0, or a dictionary in a test - and that ignorance
is what makes the provider swappable, and what lets the whole route layer
be tested without a network.

`Protocol` rather than a base class, so the Supabase implementation
inherits from nothing and the test fake does not have to import this file
to satisfy it.

Every method either returns a value or raises one of the exceptions in
`errors.py`. There is no "return None on failure" here: a caller that
forgets to check a None gets a 500, whereas a caller that forgets to
catch an exception gets the correct status code from the handler anyway.
"""

from typing import Protocol, runtime_checkable

from app.auth.models import AuthUser, Session, SignUpResult


@runtime_checkable
class IdentityProvider(Protocol):
    """Everything this API needs from an identity provider, and no more."""

    def sign_up(self, email: str, password: str) -> SignUpResult:
        """Register an account. Raises SignUpRejected if the provider refuses."""
        ...

    def sign_in(self, email: str, password: str) -> Session:
        """Exchange credentials for tokens. Raises InvalidCredentials."""
        ...

    def sign_out(self, token: str) -> None:
        """End the session behind this token. Raises InvalidToken."""
        ...

    def verify(self, token: str) -> AuthUser:
        """Who does this token belong to? Raises InvalidToken if nobody."""
        ...
