"""Stage 4 - The complete CRUD API.

Create, Read, Update, Delete - all five task endpoints, all on an
in-memory list. Every backend you will ever work on is this shape,
wearing more clothes.

Run it:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI, Response, status

from app.errors import register_error_handlers, task_not_found
from app.models import Task, TaskCreate, TaskUpdate
from app.store import store

API_VERSION = "1.0"

app = FastAPI()
register_error_handlers(app)


@app.get("/")
def root():
    """Describe the API so a newcomer knows what lives here."""
    return {
        "name": "Task API",
        "version": API_VERSION,
        "endpoints": ["/tasks"],
    }


@app.get("/health")
def health():
    """Liveness probe. Returns 200 as long as the process can answer."""
    return {"status": "ok"}


@app.get("/tasks", response_model=list[Task])
def list_tasks() -> list[Task]:
    """Return every task currently in memory."""
    return store.list_all()


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return one task by id, or 404 if no task carries that id."""
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    return task


@app.post("/tasks", response_model=Task, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate) -> Task:
    """Create a task and return it with 201 and its brand new id.

    A missing or blank title never reaches this function - Pydantic
    rejects it first, and the validation handler turns that into 400.
    """
    return store.add(payload.title)


@app.put("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, payload: TaskUpdate) -> Task:
    """Update a task's title and/or done flag and return the new version."""
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    return store.replace(task, payload.title, payload.done)


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int) -> Response:
    """Delete a task. 204 means "it worked, and there is nothing to say"."""
    task = store.get(task_id)
    if task is None:
        raise task_not_found(task_id)
    store.remove(task)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
