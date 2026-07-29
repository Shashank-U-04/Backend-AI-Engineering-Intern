"""Every error this API returns is JSON shaped like {"error": "..."}.

FastAPI's defaults are close but not identical to what the assignment
asks for, so we reshape two of them:

* HTTPException  -> {"detail": "..."}  becomes {"error": "..."}
* validation     -> HTTP 422 becomes HTTP 400, the status code the
                    assignment specifies for an invalid body.

Doing this centrally means no route handler ever has to remember it.
"""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


def error_response(status_code: int, message: str) -> JSONResponse:
    """Build the one and only error envelope this API speaks."""
    return JSONResponse(status_code=status_code, content={"error": message})


def task_not_found(task_id: int) -> HTTPException:
    """The 404 raised whenever an id does not exist."""
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task {task_id} not found",
    )


def _first_validation_message(exc: RequestValidationError) -> str:
    """Turn Pydantic's error list into one readable sentence."""
    errors = exc.errors()
    if not errors:
        return "Invalid request body"

    first = errors[0]
    # loc looks like ("body", "title"); drop the "body" prefix for readability.
    location = [str(part) for part in first.get("loc", ()) if part != "body"]
    field = ".".join(location) or "body"
    reason = first.get("msg", "is invalid")
    return f"Field '{field}': {reason}"


def register_error_handlers(app: FastAPI) -> None:
    """Attach the handlers to an app. Called once from main.py."""

    # Registering against Starlette's HTTPException (the parent class of
    # FastAPI's) catches routing errors too - an unknown path or a wrong
    # method would otherwise slip out as {"detail": ...} and break the
    # promise that every error from this API looks the same.
    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        _: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return error_response(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(
            status.HTTP_400_BAD_REQUEST, _first_validation_message(exc)
        )
