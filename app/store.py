"""The in-memory "database".

There is no database this week on purpose. Everything lives in a plain
Python list inside this process, which means: fast, simple, and gone the
moment the server stops. That last part is the whole lesson - see the
"mortality experiment" section of the README.
"""

from app.models import Task

# The three tasks the API starts life with.
SEED_TASKS: tuple[Task, ...] = (
    Task(id=1, title="Read the Week 2 brief", done=True),
    Task(id=2, title="Build the CRUD API", done=False),
    Task(id=3, title="Publish it to GitHub", done=False),
)


class TaskStore:
    """Holds tasks in memory and hands back copies, never internals.

    Every read returns a new list so callers cannot mutate the store by
    accident, and every write replaces a task rather than editing it in
    place.
    """

    def __init__(self) -> None:
        self._tasks: list[Task] = list(SEED_TASKS)

    def list_all(self) -> list[Task]:
        """Return every task, oldest id first."""
        return list(self._tasks)

    def get(self, task_id: int) -> Task | None:
        """Return one task, or None when no task carries that id."""
        return next((task for task in self._tasks if task.id == task_id), None)

    def add(self, title: str) -> Task:
        """Create a task with the next free id and return it."""
        task = Task(id=self._next_id(), title=title, done=False)
        self._tasks.append(task)
        return task

    def _next_id(self) -> int:
        """One above the highest id in use, so ids never collide.

        Using max() rather than len() matters: after deleting task 3 from
        [1, 2, 3], len() would hand out id 3 again and resurrect a
        deleted task's identity.
        """
        if not self._tasks:
            return 1
        return max(task.id for task in self._tasks) + 1


# One store shared by the whole process. Importing this module twice still
# yields the same object, so every request sees the same tasks.
store = TaskStore()
