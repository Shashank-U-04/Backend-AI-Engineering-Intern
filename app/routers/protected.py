"""Doors that need a token.

Every route here takes a `CurrentUser`, and that annotation is the lock.
By the time a function body runs, the header has been parsed and the
token verified with Supabase - and a route that forgets to ask for one
is not "unprotected by accident", it is a route in the wrong file.

Compare with Stage 3, where this module parsed its own header and called
the verifier itself. The endpoints below are shorter than that one was,
and there is nothing left in them to get wrong.
"""

from fastapi import APIRouter

from app.auth.guard import CurrentUser
from app.auth.models import AuthUser
from app.models import ErrorResponse

router = APIRouter(prefix="/protected", tags=["protected"])

UNAUTHORIZED = {
    401: {"model": ErrorResponse, "description": "Token missing, malformed, expired or invalid."},
    503: {"model": ErrorResponse, "description": "Auth is not configured on this server."},
}


@router.get(
    "/profile",
    response_model=AuthUser,
    summary="Read your own profile",
    response_description="The caller's user record, as Supabase holds it.",
    responses=UNAUTHORIZED,
)
def profile(user: CurrentUser) -> AuthUser:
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
    return user


@router.get(
    "/dashboard",
    summary="A second protected route, to prove the guard is reusable",
    response_description="A greeting addressed to the verified caller.",
    responses=UNAUTHORIZED,
)
def dashboard(user: CurrentUser) -> dict[str, object]:
    """The checkpoint for Stage 4, and the argument for the dependency.

    This endpoint contains no security code whatsoever. It does not know
    what a header is, has never heard of Bearer, and cannot be given a
    token by anyone - and it is nonetheless impossible to reach without a
    verified one. That is the difference between security you have to
    remember and security you have to opt out of.
    """
    return {
        "message": f"Welcome back, {user.email}.",
        "user_id": user.id,
        "member_since": user.created_at,
    }
