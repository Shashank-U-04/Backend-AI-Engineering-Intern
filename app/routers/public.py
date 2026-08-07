"""Doors with no lock on them.

Worth having as its own file even for one endpoint. "Which routes are
open to the world?" is a question somebody will eventually ask in a
hurry - during a security review, or after an incident - and the honest
answer should be a file listing rather than a careful read of every
decorator in the project.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/public", tags=["public"])


@router.get(
    "/info",
    summary="Read public information",
    response_description="A greeting that anybody may read.",
)
def public_info() -> dict[str, str]:
    """Open to everyone. No header, no token, no account needed.

    The control in the experiment. When `/protected/profile` returns 401
    it has to be possible to tell "my token is wrong" from "the server is
    broken" - and this endpoint answering 200 to the same client, in the
    same second, is what makes that distinction.
    """
    return {"message": "Welcome stranger! This info is public."}
