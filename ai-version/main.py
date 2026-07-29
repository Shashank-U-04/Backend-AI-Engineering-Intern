"""AI-generated Task API — QUARANTINED. Not imported by the real app.

This is the output of the prompt in PROMPT.md, kept exactly as generated so the
comparison in COMPARISON.md stays honest. Do not fix the bugs in this file —
they are the evidence.

Run it on a different port so it can sit alongside the hand-built app:
    uvicorn ai-version.main:app --port 8001
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="To-Do API", version="1.0.0")


class Task(BaseModel):
    id: int
    title: str
    done: bool


class TaskCreate(BaseModel):
    title: str


class TaskUpdate(BaseModel):
    title: str | None = None
    done: bool | None = None


# In-memory storage
tasks: list[Task] = [
    Task(id=1, title="Learn FastAPI", done=True),
    Task(id=2, title="Build a REST API", done=False),
    Task(id=3, title="Deploy to production", done=False),
]


@app.get("/")
def read_root():
    return {"message": "To-Do API", "docs": "/docs"}


@app.get("/tasks", response_model=list[Task])
def get_tasks():
    """Get all tasks."""
    return tasks


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int):
    """Get a single task by id."""
    for task in tasks:
        if task.id == task_id:
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(task: TaskCreate):
    """Create a new task."""
    new_id = len(tasks) + 1
    new_task = Task(id=new_id, title=task.title, done=False)
    tasks.append(new_task)
    return new_task


@app.put("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, update: TaskUpdate):
    """Update an existing task."""
    for i, task in enumerate(tasks):
        if task.id == task_id:
            if update.title is not None:
                task.title = update.title
            if update.done is not None:
                task.done = update.done
            tasks[i] = task
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    """Delete a task."""
    for i, task in enumerate(tasks):
        if task.id == task_id:
            tasks.pop(i)
            return
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
