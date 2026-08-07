"""Auth failures as domain exceptions, translated to HTTP in one place.

`app/storage/` never imports fastapi, and neither does anything here that
talks to Supabase. The provider raises "these credentials are wrong",
not "401" - it has no opinion about HTTP, and could be called from a CLI
or a background job without one.

The mapping from meaning to status code lives here, once, and is
registered on the app next to the handlers in `app/errors.py`. Every body
still comes out as `{"error": "..."}`, so an auth failure is
indistinguishable in shape from a 404 on a task.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.errors import error_response


class AuthError(Exception):
    """Base class: something about who you are went wrong.

    `status_code` and `message` are class attributes so each subclass is
    a one-line statement of what it means and what that costs.
    """

    status_code: int = status.HTTP_401_UNAUTHORIZED
    message: str = "Authentication failed"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message


class MissingToken(AuthError):
    """No Authorization header, or one this API cannot read.

    The assignment folds three cases into this one - header absent,
    header malformed, header present but empty - and that is also the
    right answer: telling a caller *which* way their credentials were
    wrong helps an attacker more than a client.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Access token required"


class InvalidToken(AuthError):
    """The token was well-formed but Supabase would not vouch for it.

    Expired, tampered with, signed by someone else, or belonging to a
    session that has since been signed out. All the same answer, for the
    same reason as above.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Invalid or expired token"


class InvalidCredentials(AuthError):
    """Wrong email, wrong password, or an account that does not exist.

    One message for all three, and the wording is Supabase's own. An API
    that says "no such user" for one and "wrong password" for the other
    has just turned its login form into a tool for discovering which
    email addresses have accounts.
    """

    status_code = status.HTTP_401_UNAUTHORIZED
    message = "Invalid login credentials"


class SignUpRejected(AuthError):
    """Supabase refused to create the account, and said why.

    The only auth error that forwards the provider's own message, because
    here it is genuinely useful to the person typing - "Password should
    be at least 6 characters" is advice, not a disclosure.
    """

    status_code = status.HTTP_400_BAD_REQUEST
    message = "Sign up failed"


class AuthUnavailable(AuthError):
    """Auth is switched off - no SUPABASE_URL and SUPABASE_KEY.

    503 rather than 500: nothing is broken, the feature simply is not
    turned on in this deployment. Distinguishable from "your token is
    bad", which is the point - a client retrying forever against a 401 it
    can never satisfy is a worse outcome than being told the door does
    not exist here.
    """

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = "Authentication is not configured on this server"


class ProviderUnreachable(AuthError):
    """Supabase is configured but did not answer.

    502, because this service is a gateway to the identity provider for
    the duration of the request, and the failure is upstream. Not 401:
    the caller's token may well be perfect.
    """

    status_code = status.HTTP_502_BAD_GATEWAY
    message = "The identity provider is unreachable"


def register_auth_error_handlers(app: FastAPI) -> None:
    """Turn every AuthError into the API's standard error envelope."""

    @app.exception_handler(AuthError)
    async def _auth_error_handler(_: Request, exc: AuthError) -> JSONResponse:
        response = error_response(exc.status_code, exc.message)

        # RFC 9110 says a 401 must say how to authenticate. Without this
        # header a 401 is technically malformed - and it is what tells a
        # client to go and get a token rather than just retry.
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response
