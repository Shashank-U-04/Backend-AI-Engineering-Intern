"""The guard at the door, written once.

Stage 3 had `/protected/profile` reading its own header and calling the
verifier itself. That works, and it does not scale: every new protected
route is another chance to forget, and forgetting fails *silently* - the
endpoint keeps working, for everybody, and nothing in the test suite
necessarily notices.

FastAPI's answer is a dependency. `current_user` runs before the route
body, and a route that asks for a `CurrentUser` cannot run without one:

    @router.get("/dashboard")
    def dashboard(user: CurrentUser) -> dict[str, str]:
        ...            # by the time this line runs, the token is verified

"Middleware" is the assignment's word and the idea is the same, but a
dependency is the better tool here. Middleware sees every request and has
to work out from the path whether this one needs a token - a rule written
in one place about routes defined somewhere else, which drifts the moment
a path is renamed. A dependency is attached to the route it protects, so
the protection moves with it, and it can *return* something: the caller
gets the verified user rather than having to fish it back out of the
request.

There are two dependencies rather than one because logout needs the raw
token to revoke it, while every other protected route wants the user.
Layering them means the header is parsed in exactly one place either way.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.errors import MissingToken
from app.auth.identity import get_provider
from app.auth.models import AuthUser
from app.auth.provider import IdentityProvider

# `auto_error=False` is the load-bearing argument. Left at its default,
# FastAPI answers a missing header itself - with 403 and
# `{"detail": "Not authenticated"}`, which is the wrong status code and
# the wrong body shape for this API. Turning it off means the scheme
# still documents itself in OpenAPI (this is what puts the padlock in
# Swagger UI) while the actual refusal stays ours to phrase.
bearer_scheme = HTTPBearer(
    scheme_name="SupabaseJWT",
    description="The `access_token` from `POST /auth/login`. Paste it alone - Swagger adds the word Bearer.",
    auto_error=False,
)

Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


def bearer_token(credentials: Credentials) -> str:
    """The raw token, or 401 if the header was absent or unreadable.

    `HTTPBearer` has already dealt with the tedious half: no header, no
    scheme, a scheme that is not Bearer (compared case-insensitively, as
    the RFC requires) all arrive here as None. What it does not catch is
    `Authorization: Bearer` followed by nothing but spaces, which is why
    the emptiness check stays.
    """
    if credentials is None or not credentials.credentials.strip():
        raise MissingToken()
    return credentials.credentials.strip()


def current_user(
    token: Annotated[str, Depends(bearer_token)],
    provider: Annotated[IdentityProvider, Depends(get_provider)],
) -> AuthUser:
    """Verify the token with the provider and return whoever owns it.

    Raises rather than returning None. A dependency that could hand back
    None would put the burden of checking on every route that uses it,
    which is the failure mode this file exists to remove.
    """
    return provider.verify(token)


# Two aliases, so a protected route reads as a sentence and the
# protection is visible in the signature rather than buried in the body.
CurrentUser = Annotated[AuthUser, Depends(current_user)]
BearerToken = Annotated[str, Depends(bearer_token)]
