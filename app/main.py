"""Stage 2 - Read: list every task, or fetch one by id.

The "database" is a list in app/store.py. Asking for an id that isn't
there returns 404 with a JSON error, never an empty 200 - status codes
are how machines read your answers.

Run it:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app.errors import register_error_handlers, task_not_found
from app.models import Task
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
