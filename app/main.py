"""The complete CRUD API, fully documented.

Create, Read, Update, Delete - all five task endpoints, now reading and
writing a SQLite database. Every backend you will ever work on is this
shape, wearing more clothes.

This file is worth reading as the answer to "what did the database
change?". Almost nothing: an import, a startup hook, and one new query
parameter. Every URL, status code and response shape predates the
database and survived it, because nothing here knows SQL exists.

FastAPI reads the type hints, docstrings and models below and writes the
OpenAPI spec itself, which Swagger UI then renders at /docs. The
documentation cannot drift from the code, because it *is* the code.

Run it:  uvicorn app.main:app --reload
Docs:    http://localhost:8000/docs
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Response, status

from app.auth import client as supabase_client
from app.auth.errors import register_auth_error_handlers
from app.db import init_db
from app.errors import register_error_handlers, task_not_found
from app.models import ErrorResponse, Task, TaskCreate, TaskUpdate
from app.routers import auth as auth_routes
from app.routers import protected as protected_routes
from app.routers import public as public_routes
from app.store import store

logger = logging.getLogger("app")

API_VERSION = "1.1"

DESCRIPTION = """
A small to-do API built for **FlyRank Backend AI Engineering** — BE-01 (CRUD),
A1 (SQLite), A3 (Postgres in Docker) and A4 (Supabase Auth).

Tasks are stored in a database, so they survive a restart. Swapping that
database twice changed no endpoint, no request body and no response — which was
the point of those exercises.

**Authentication.** `POST /auth/signup` then `POST /auth/login` gets you an
`access_token`. Click **Authorize** 🔓 above, paste the token, and the padlocked
endpoints below will work from *Try it out*.

Every error comes back as `{"error": "..."}` with a meaningful status code.
"""

TAGS_METADATA = [
    {"name": "meta", "description": "Service identity and health checks."},
    {
        "name": "auth",
        "description": (
            "The front gate. Create an account, exchange credentials for a JWT, "
            "and give it back up. Supabase issues and revokes the tokens; this "
            "API never sees a stored password."
        ),
    },
    {
        "name": "public",
        "description": "Open to everyone. No header, no token, no account.",
    },
    {
        "name": "protected",
        "description": (
            "Requires `Authorization: Bearer <access_token>`. Every one of these "
            "is verified with Supabase before the handler runs — 401 if the token "
            "is missing, malformed, expired, invalid or signed out."
        ),
    },
    {"name": "tasks", "description": "Full CRUD over the to-do list."},
    {"name": "extras", "description": "Counting and reseeding - the optional stage."},
]

# Reusable response documentation, so Swagger shows the error shape
# on every endpoint that can produce one.
NOT_FOUND = {
    404: {"model": ErrorResponse, "description": "No task carries that id."}
}
BAD_REQUEST = {
    400: {"model": ErrorResponse, "description": "The request body is missing or invalid."}
}

@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Prepare the database before the first request arrives.

    Everything before the `yield` runs once at startup, everything after
    it once at shutdown. Creating the schema here - rather than at import
    time - means importing this module never has the side effect of
    writing a file to disk.
    """
    # uvicorn configures its own loggers and leaves the root one without
    # a handler, so an app log line would go nowhere without this.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")

    init_db()
    logger.info("Server running and %s", supabase_client.describe())
    yield


app = FastAPI(
    title="Task API",
    lifespan=lifespan,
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
register_auth_error_handlers(app)

app.include_router(auth_routes.router)
app.include_router(public_routes.router)
app.include_router(protected_routes.router)


@app.get("/", tags=["meta"], summary="What is this API?")
def root() -> dict[str, object]:
    """Describe the API so a newcomer knows what lives here."""
    return {
        "name": "Task API",
        "version": API_VERSION,
        "endpoints": ["/tasks", "/auth", "/public/info", "/protected/profile"],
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
    summary="List tasks, with optional filtering and paging",
    response_description="The tasks matching your filters.",
)
def list_tasks(
    done: Annotated[
        bool | None,
        Query(description="Keep only finished (`true`) or unfinished (`false`) tasks."),
    ] = None,
    search: Annotated[
        str | None,
        Query(description="Keep only tasks whose title contains this text."),
    ] = None,
    limit: Annotated[
        int | None,
        Query(ge=1, le=100, description="Maximum number of tasks to return."),
    ] = None,
    offset: Annotated[
        int,
        Query(ge=0, description="How many tasks to skip before returning any."),
    ] = 0,
    sort: Annotated[
        Literal["id", "title", "done", "created_at"],
        Query(description="Which column to order by. Ties break on id."),
    ] = "id",
) -> list[Task]:
    """Return the to-do list, narrowed by whichever filters you pass.

    With no query parameters this returns everything, which is fine for a
    list of three - see the README on why real APIs stop doing that.

    `sort` is a fixed set of values rather than free text because it ends
    up in an ORDER BY clause, which cannot be a bound parameter. Typing it
    as a Literal means FastAPI rejects anything else with 400 before the
    store ever sees it.
    """
    return store.query(
        done=done, search=search, limit=limit, offset=offset, sort=sort
    )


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


@app.get(
    "/stats",
    tags=["extras"],
    summary="Count tasks by state",
    response_description="How many tasks are total, done and still open.",
)
def stats() -> dict[str, int]:
    """Return counts rather than rows.

    The first endpoint here that computes an answer instead of just
    handing back what it stored.
    """
    return store.stats()


@app.post(
    "/reset",
    response_model=list[Task],
    tags=["extras"],
    summary="Restore the three seed tasks",
    response_description="The freshly reseeded list.",
)
def reset() -> list[Task]:
    """Wipe the list and put the three example tasks back.

    Handy for demos, and for re-running the curl cycle from a known
    starting point.
    """
    return store.reset()
