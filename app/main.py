"""Stage 5 - The complete CRUD API, fully documented.

Create, Read, Update, Delete - all five task endpoints, all on an
in-memory list. Every backend you will ever work on is this shape,
wearing more clothes.

FastAPI reads the type hints, docstrings and models below and writes the
OpenAPI spec itself, which Swagger UI then renders at /docs. The
documentation cannot drift from the code, because it *is* the code.

Run it:  uvicorn app.main:app --reload
Docs:    http://localhost:8000/docs
"""

from fastapi import FastAPI, Response, status

from app.errors import register_error_handlers, task_not_found
from app.models import ErrorResponse, Task, TaskCreate, TaskUpdate
from app.store import store

API_VERSION = "1.0"

DESCRIPTION = """
A small to-do API built for **FlyRank Backend AI Engineering, Week 2 (BE-01)**.

Tasks live in an in-memory Python list, so **everything resets when the
server restarts**. That is deliberate: it is the problem a database exists
to solve, and next week's assignment solves it.

Every error comes back as `{"error": "..."}` with a meaningful status code.
"""

TAGS_METADATA = [
    {"name": "meta", "description": "Service identity and health checks."},
    {"name": "tasks", "description": "Full CRUD over the to-do list."},
]

# Reusable response documentation, so Swagger shows the error shape
# on every endpoint that can produce one.
NOT_FOUND = {
    404: {"model": ErrorResponse, "description": "No task carries that id."}
}
BAD_REQUEST = {
    400: {"model": ErrorResponse, "description": "The request body is missing or invalid."}
}

app = FastAPI(
    title="Task API",
    description=DESCRIPTION,
    version=API_VERSION,
    openapi_tags=TAGS_METADATA,
    contact={
        "name": "Shashank U",
        "url": "https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern",
    },
    license_info={"name": "MIT"},
)
register_error_handlers(app)


@app.get("/", tags=["meta"], summary="What is this API?")
def root() -> dict[str, object]:
    """Describe the API so a newcomer knows what lives here."""
    return {
        "name": "Task API",
        "version": API_VERSION,
        "endpoints": ["/tasks"],
    }


@app.get("/health", tags=["meta"], summary="Is the server alive?")
def health() -> dict[str, str]:
    """Liveness probe. Returns 200 as long as the process can answer.

    Uptime monitors, load balancers and container orchestrators all poll
    an endpoint exactly like this one.
    """
    return {"status": "ok"}


@app.get(
    "/tasks",
    response_model=list[Task],
    tags=["tasks"],
    summary="List every task",
    response_description="All tasks currently in memory.",
)
def list_tasks() -> list[Task]:
    """Return the whole to-do list."""
    return store.list_all()


@app.get(
    "/tasks/{task_id}",
    response_model=Task,
    tags=["tasks"],
    summary="Get one task by id",
    response_description="The requested task.",
    responses=NOT_FOUND,
)
def get_task(task_id: int) -> Task:
    """Return one task by id, or 404 if no task carries that id."""
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    return task


@app.post(
    "/tasks",
    response_model=Task,
    status_code=status.HTTP_201_CREATED,
    tags=["tasks"],
    summary="Create a task",
    response_description="The newly created task, including its server-assigned id.",
    responses=BAD_REQUEST,
)
def create_task(payload: TaskCreate) -> Task:
    """Create a task and return it with 201 and its brand new id.

    A missing or blank title never reaches this function - Pydantic
    rejects it first, and the validation handler turns that into 400.
    """
    return store.add(payload.title)


@app.put(
    "/tasks/{task_id}",
    response_model=Task,
    tags=["tasks"],
    summary="Update a task",
    response_description="The task after the change.",
    responses={**NOT_FOUND, **BAD_REQUEST},
)
def update_task(task_id: int, payload: TaskUpdate) -> Task:
    """Update a task's title and/or done flag and return the new version.

    Send either field on its own - flipping `done` does not require
    resending the title.
    """
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    return store.replace(task, payload.title, payload.done)


@app.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["tasks"],
    summary="Delete a task",
    response_description="Deleted. The response body is empty by design.",
    responses=NOT_FOUND,
)
def delete_task(task_id: int) -> Response:
    """Delete a task. 204 means "it worked, and there is nothing to say"."""
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    store.remove(task)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
