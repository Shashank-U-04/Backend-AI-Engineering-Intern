"""Stage 3 - Create: POST a new task.

The server assigns the id and sets done to false. The client only gets
to choose the title, and even that is checked before it is trusted.

Run it:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI, status

from app.errors import register_error_handlers, task_not_found
from app.models import Task, TaskCreate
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
