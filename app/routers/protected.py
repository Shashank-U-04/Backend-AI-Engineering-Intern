"""Doors that need a token.

Stage 2 of the assignment, and deliberately only half of the job: this
route reads the `Authorization` header and refuses anything it cannot
parse, but it does not yet ask whether the token is *real*. Stage 3 adds
that.

Leaving the halfway state in the history is the point. As written, this
endpoint accepts any string at all after the word "Bearer" - which is
worth seeing, because "the header was there" is exactly the check a
tired reviewer waves through as if it meant something. Parsing a
credential is not verifying it.
"""

from fastapi import APIRouter, Request

from app.auth.errors import MissingToken
from app.models import ErrorResponse

router = APIRouter(prefix="/protected", tags=["protected"])

BEARER_PREFIX = "bearer"

UNAUTHORIZED = {
    401: {"model": ErrorResponse, "description": "Token missing, malformed, or rejected."},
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
    summary="Read your own profile",
    response_description="The caller's user record.",
    responses=UNAUTHORIZED,
)
def profile(request: Request) -> dict[str, object]:
    """Requires `Authorization: Bearer <token>`.

    Stage 2 only checks that a token was *presented*. What it is worth is
    Supabase's question to answer, and Stage 3 goes and asks.
    """
    token = extract_bearer_token(request)

    return {
        "token_received": True,
        "token_verified": False,
        "note": "Stage 2 only parses the header. Stage 3 verifies the token.",
        "token_preview": f"{token[:8]}...",
    }
