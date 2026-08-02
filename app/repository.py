"""The contract a storage backend has to satisfy.

This is the file the whole assignment turns on. Week 3 A1 replaced a
Python list with SQLite and the routes did not change - but that was a
claim resting on my having been careful. Writing the interface down turns
it into something the type checker can enforce: any class that satisfies
`TaskRepository` can be dropped into `main.py` and the API behaves the
same.

There are two implementations of it today, `storage/sqlite.py` and
`storage/postgres.py`, and `store.py` picks between them at startup. The
routes cannot tell which one they got, which is the point.

`Protocol` rather than an abstract base class: the implementations do not
inherit from anything, they simply have the right methods. That is
"structural typing" - the same idea as a duck test, but checked. It also
means a test double satisfies the interface without importing this file.
"""

from typing import Protocol, runtime_checkable

from app.models import Task

# Every backend must accept these sort keys. Each translates them into its
# own dialect - SQLite needs COLLATE NOCASE where Postgres wants LOWER() -
# which is exactly the kind of difference an interface exists to hide.
SORT_KEYS = ("id", "title", "done", "created_at")

DEFAULT_SORT = "id"


@runtime_checkable
class TaskRepository(Protocol):
    """Everything the API needs from storage, and nothing more.

    Note what is absent: no `connect`, no `commit`, no cursor, no SQL. A
    caller cannot tell from this interface whether tasks live in a file, a
    server, or a dictionary - and that ignorance is what lets the backend
    be swapped.
    """

    def list_all(self) -> list[Task]:
        """Every task, oldest id first."""
        ...

    def query(
        self,
        done: bool | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        sort: str = DEFAULT_SORT,
    ) -> list[Task]:
        """Filter, search, sort and paginate - filters applied before paging."""
        ...

    def get(self, task_id: int) -> Task | None:
        """One task, or None when no row carries that id."""
        ...

    def add(self, title: str) -> Task:
        """Create a task and return it, id assigned by the backend."""
        ...

    def replace(self, task: Task, title: str | None, done: bool | None) -> Task:
        """Update whichever fields were supplied; None means "leave alone"."""
        ...

    def remove(self, task: Task) -> None:
        """Delete a task that the caller has already confirmed exists."""
        ...

    def stats(self) -> dict[str, int]:
        """Counts by state: total, done, open."""
        ...

    def reset(self) -> list[Task]:
        """Empty the store and restore the three example tasks."""
        ...

    def init(self) -> None:
        """Create the schema if missing and seed it if empty.

        Called once at startup. Must be safe to run on every boot - the
        second call and the five-hundredth are both no-ops.
        """
        ...
