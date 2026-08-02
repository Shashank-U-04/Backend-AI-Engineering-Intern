"""The task store, now backed by SQL instead of a Python list.

Same class, same method names, same return types as last week - the
routes in `main.py` did not have to change a line. What changed is what
happens inside: `list_all()` used to copy a list, and now it runs a
SELECT.

Migration in progress: reads are on SQLite (Stage 1). Writes land in
Stages 2 and 3.

Two rules this module follows without exception:

1. **Values go in as parameters, never as string formatting.** Every `?`
   below is a placeholder the database binds separately from the SQL
   text, so a title of `'); DROP TABLE tasks; --` is stored as that
   exact string rather than executed. f-string SQL is how injection
   happens.
2. **Rows are translated at the boundary.** SQLite hands back 0 and 1
   for `done`; nothing outside this file should ever have to know that.
"""

import sqlite3

from app.db import connect
from app.models import Task

# ORDER BY cannot be a bound parameter - it is part of the query's
# structure, not a value - so the only safe way to let a client choose it
# is to look their choice up in a table of clauses I wrote myself. The
# request never reaches the SQL text.
SORT_ORDERS: dict[str, str] = {
    "id": "id",
    "title": "title COLLATE NOCASE, id",
    "done": "done, id",
    "created_at": "created_at, id",
}

DEFAULT_SORT = "id"


def _to_task(row: sqlite3.Row) -> Task:
    """Turn one database row into the Task the API promises.

    `bool(row["done"])` is the whole reason this function exists: the
    column holds 0 or 1, and the JSON contract says `true`/`false`.
    """
    return Task(id=row["id"], title=row["title"], done=bool(row["done"]))


def _like_pattern(search: str) -> str:
    """Wrap a search term in wildcards, escaping the ones it contains.

    Without this, searching for `100%` would have its `%` read as "match
    anything" and quietly return every task. `_` has the same problem.
    """
    escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class TaskStore:
    """Reads and writes tasks. Holds no data of its own.

    Last week this class *was* the data - a list plus an id counter.
    Now the data is in `tasks.db` and this object only knows how to ask
    for it, which is why it has no `__init__`: there is nothing to
    initialise, and two instances would behave identically.
    """

    def list_all(self) -> list[Task]:
        """Return every task, oldest id first."""
        with connect() as connection:
            rows = connection.execute("SELECT * FROM tasks ORDER BY id").fetchall()
        return [_to_task(row) for row in rows]

    def query(
        self,
        done: bool | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        sort: str = DEFAULT_SORT,
    ) -> list[Task]:
        """Filter, search, sort and paginate - all of it in one statement.

        Last week this walked the list four times in Python. Now the
        database does the work and returns only the rows that survive,
        which is the entire argument for putting data in one: filtering a
        million rows down to ten should not require moving a million rows
        into the application first.
        """
        conditions: list[str] = []
        parameters: list[object] = []

        if done is not None:
            # int(True) is 1, which is what the column actually stores.
            conditions.append("done = ?")
            parameters.append(int(done))

        if search and search.strip():
            # LIKE is case-insensitive for ASCII in SQLite, which is the
            # behaviour the API already promised.
            conditions.append(r"title LIKE ? ESCAPE '\'")
            parameters.append(_like_pattern(search.strip()))

        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        order = SORT_ORDERS.get(sort, SORT_ORDERS[DEFAULT_SORT])

        # SQLite will not accept OFFSET without LIMIT, and -1 is its
        # documented way of saying "no limit".
        parameters += [limit if limit is not None else -1, offset]

        with connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM tasks{where} ORDER BY {order} LIMIT ? OFFSET ?",
                parameters,
            ).fetchall()
        return [_to_task(row) for row in rows]

    def get(self, task_id: int) -> Task | None:
        """Return one task, or None when no row carries that id."""
        with connect() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return _to_task(row) if row else None

    def add(self, title: str) -> Task:
        """Insert a task and return it, id included.

        Note what is *not* here: no id counter. Last week this class had
        to track `_next_id` itself and be careful never to reuse a value.
        Now the column is AUTOINCREMENT and the database owns that
        problem - including keeping it correct if two requests insert at
        the same moment, which the counter never really did.

        `lastrowid` is the id the INSERT just assigned. Reading the row
        back on the same connection means the returned task is what is
        actually stored, defaults and all, rather than what I hoped was
        stored.
        """
        with connect() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title, done) VALUES (?, 0)",
                (title,),
            )
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _to_task(row)

    def replace(self, task: Task, title: str | None, done: bool | None) -> Task:
        """Update a task. Migrates to SQL in Stage 3."""
        raise NotImplementedError("UPDATE arrives in Stage 3")

    def remove(self, task: Task) -> None:
        """Delete a task. Migrates to SQL in Stage 3."""
        raise NotImplementedError("DELETE arrives in Stage 3")

    def stats(self) -> dict[str, int]:
        """Count tasks by state. Migrates to SQL in Stage 3."""
        raise NotImplementedError("COUNT arrives in Stage 3")

    def reset(self) -> list[Task]:
        """Restore the seed tasks. Migrates to SQL in Stage 3."""
        raise NotImplementedError("Reseeding arrives in Stage 3")


# One store shared by the whole process - but now it is a stateless
# gateway to a file, not the data itself. Two of these would be fine.
store = TaskStore()
