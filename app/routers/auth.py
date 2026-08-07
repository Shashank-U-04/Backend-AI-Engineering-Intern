"""The front gate: sign up and log in.

Both routes are thin on purpose. They validate presence, hand the
credentials to the provider, and shape the answer - the password is never
inspected, never logged, and never stored here. It exists in this process
for the microseconds between parsing the request and handing it to the
SDK, and that is the most this service should ever know about it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.auth.guard import BearerToken, CurrentUser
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


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="End the session behind your token",
    response_description="Logged out. The response body is empty by design.",
    responses={
        401: {"model": ErrorResponse, "description": "Token missing, malformed, expired or invalid."},
        503: {"model": ErrorResponse, "description": "Auth is not configured on this server."},
    },
)
def logout(user: CurrentUser, token: BearerToken, provider: Provider) -> Response:
    """Revoke the token, server side. 204 - it worked, there is nothing to say.

    This route asks for two things and uses both. `CurrentUser` is the
    lock: you cannot log out a session you cannot prove you own, which
    stops `POST /auth/logout` with a stolen-looking string from being a
    way to knock other people offline. `BearerToken` is the token itself,
    because revoking it means naming it.

    The revocation is the part that makes this endpoint mean anything. A
    logout that only tells the client to forget its copy leaves the token
    valid until it expires - so anyone who already had it, which is the
    entire threat model, is still inside. After this call Supabase
    refuses the token, and the next `/protected/profile` with it is a 401.
    """
    provider.sign_out(token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
