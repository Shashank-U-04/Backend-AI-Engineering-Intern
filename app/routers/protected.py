"""Doors that need a token.

Stage 3 closes the hole Stage 2 left open. The header is still parsed the
same way, but the token now goes to Supabase to be checked before the
route body runs, so a string that merely *looks* like a credential no
longer opens anything.

The route is still doing this work itself, one endpoint at a time, which
is the arrangement Stage 4 replaces. Two endpoints in, the cost of the
approach is already visible: every new protected route is another chance
to forget the check entirely, and forgetting it fails silently - the
endpoint works perfectly, for everybody.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.auth.errors import MissingToken
from app.auth.identity import get_provider
from app.auth.models import AuthUser
from app.auth.provider import IdentityProvider
from app.models import ErrorResponse

router = APIRouter(prefix="/protected", tags=["protected"])

Provider = Annotated[IdentityProvider, Depends(get_provider)]

BEARER_PREFIX = "bearer"

UNAUTHORIZED = {
    401: {"model": ErrorResponse, "description": "Token missing, malformed, expired or invalid."},
    503: {"model": ErrorResponse, "description": "Auth is not configured on this server."},
}


def extract_bearer_token(request: Request) -> str:
    """Pull the token out of `Authorization: Bearer <token>`, or refuse.

    The scheme is compared case-insensitively because RFC 9110 says it is
    case-insensitive - real clients send "bearer", "Bearer" and "BEARER",
    and rejecting two of the three would be this API inventing a rule.

    Everything else is refused with the same message. A caller who sends
    `Basic` credentials, sends nothing, or sends the word Bearer on its
    own has made three different mistakes and gets one answer, because
    explaining which part they got wrong is more useful to someone
    guessing than to someone with a legitimate client.
    """
    header = request.headers.get("Authorization")
    if not header:
        raise MissingToken()

    scheme, _, token = header.partition(" ")
    if scheme.lower() != BEARER_PREFIX or not token.strip():
        raise MissingToken()

    return token.strip()


@router.get(
    "/profile",
    response_model=AuthUser,
    summary="Read your own profile",
    response_description="The caller's user record, as Supabase holds it.",
    responses=UNAUTHORIZED,
)
def profile(request: Request, provider: Provider) -> AuthUser:
    """Requires `Authorization: Bearer <token>`. Returns who you are.

    Note whose id this is: the token's. The route never reads a user id
    from the URL or the body, so there is no version of this endpoint
    that returns somebody else's profile - not because a check forbids
    it, but because the identity comes from the credential rather than
    from anything the caller typed.

    That distinction is most of what authorization bugs are made of. An
    endpoint that takes `/profile/{user_id}` and verifies the token
    without comparing the two is authenticated and still wide open.
    """
    token = extract_bearer_token(request)
    return provider.verify(token)
