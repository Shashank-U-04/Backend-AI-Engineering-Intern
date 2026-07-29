"""Pydantic models - the shape of every task that enters or leaves the API.

Pydantic is what lets FastAPI validate incoming JSON *and* describe it in
the OpenAPI spec at the same time. One definition, two jobs.
"""

from pydantic import BaseModel, Field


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
