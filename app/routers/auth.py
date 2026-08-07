"""The front gate: sign up and log in.

Both routes are thin on purpose. They validate presence, hand the
credentials to the provider, and shape the answer - the password is never
inspected, never logged, and never stored here. It exists in this process
for the microseconds between parsing the request and handing it to the
SDK, and that is the most this service should ever know about it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth.identity import get_provider
from app.auth.models import Credentials, Session, SignUpResult
from app.auth.provider import IdentityProvider
from app.models import ErrorResponse

router = APIRouter(prefix="/auth", tags=["auth"])

Provider = Annotated[IdentityProvider, Depends(get_provider)]

BAD_CREDENTIALS = {
    400: {"model": ErrorResponse, "description": "Email or password missing, blank, or refused by the provider."},
    401: {"model": ErrorResponse, "description": "The credentials do not match an account."},
    503: {"model": ErrorResponse, "description": "Auth is not configured on this server."},
}


@router.post(
    "/signup",
    response_model=SignUpResult,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user account",
    response_description="The new user, as Supabase created it.",
    responses=BAD_CREDENTIALS,
)
def signup(credentials: Credentials, provider: Provider) -> SignUpResult:
    """Register an account with an email and a password.

    201, because this creates something that did not exist before. The
    new user comes back; no token does - signing up is not signing in,
    and conflating them is how "confirm your email" quietly stops
    working.
    """
    return provider.sign_up(credentials.email, credentials.password)


@router.post(
    "/login",
    response_model=Session,
    summary="Exchange credentials for a JWT",
    response_description="An access token, a refresh token, and who they belong to.",
    responses=BAD_CREDENTIALS,
)
def login(credentials: Credentials, provider: Provider) -> Session:
    """Log in and receive the pass that opens protected routes.

    200 rather than 201: logging in creates a session on Supabase's side,
    but from this API's point of view it is a lookup that returns a
    token. Nothing at a URL this client can visit came into existence.

    A wrong password and an email that has never signed up produce the
    identical 401 with the identical message. That is not vagueness for
    its own sake - distinguishing them turns this endpoint into a way to
    ask "does this person have an account here?".
    """
    return provider.sign_in(credentials.email, credentials.password)
