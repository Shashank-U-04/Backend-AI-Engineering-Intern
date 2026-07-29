"""Pydantic models - the shape of every task that enters or leaves the API.

Pydantic is what lets FastAPI validate incoming JSON *and* describe it in
the OpenAPI spec at the same time. One definition, two jobs.
"""

from pydantic import BaseModel, Field, field_validator

MAX_TITLE_LENGTH = 200


def _clean_title(value: str) -> str:
    """Trim a title and refuse it if nothing meaningful is left.

    A title of "   " is not a title. Rejecting it here means every route
    that accepts a title gets the same rule for free.
    """
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("title must not be empty")
    return cleaned


class Task(BaseModel):
    """A single to-do item, exactly as the API returns it."""

    id: int = Field(..., description="Unique task id, assigned by the server.")
    title: str = Field(..., description="What needs doing.")
    done: bool = Field(..., description="Whether the task is finished.")

    model_config = {
        "json_schema_extra": {
            "example": {"id": 1, "title": "Read the Week 2 brief", "done": True}
        }
    }


class TaskCreate(BaseModel):
    """What a client is allowed to send to POST /tasks.

    Note what is *missing*: no `id` and no `done`. The server owns those.
    A client that tries to pick its own id is politely ignored, which is
    why this model exists separately from Task.
    """

    title: str = Field(
        ...,
        max_length=MAX_TITLE_LENGTH,
        description="What needs doing. Required, and must not be blank.",
    )

    _validate_title = field_validator("title")(_clean_title)

    model_config = {"json_schema_extra": {"example": {"title": "Buy milk"}}}
