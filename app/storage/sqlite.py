"""The SQLite backend - Week 3 A1's work, now one implementation of two.

Unchanged in behaviour from the version that shipped in A1. What changed
is its status: it used to be *the* store, and it is now a class satisfying
`TaskRepository` that happens to be the one you get when `DATABASE_URL` is
not set.

Keeping it is not sentimentality. It is what lets `pytest` and CI run the
whole suite with no database server anywhere, and it is what makes the
claim "the interface holds" checkable - the same tests run against this
and against Postgres, and both pass.

Two rules this module follows without exception:

1. **Values go in as parameters, never as string formatting.** Every `?`
   below is a placeholder the database binds separately from the SQL
   text, so a title of `'); DROP TABLE tasks; --` is stored as that
   exact string rather than executed.
2. **Rows are translated at the boundary.** SQLite hands back 0 and 1
   for `done`; nothing outside this file should ever have to know that.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import sqlite_path
from app.models import Task
from app.repository import DEFAULT_SORT

# `IF NOT EXISTS` is what makes startup idempotent - the app can run this
# on every boot and it only does something the first time.
#
# Column notes, because SQLite is not like other databases:
#   id          INTEGER PRIMARY KEY AUTOINCREMENT - never reuses an id, even
#               after the newest row is deleted.
#   done        SQLite has no BOOLEAN type. It stores 0 and 1, and the CHECK
#               constraint stops anything else getting in.
#   created_at  Written by the database, not by Python, so the timestamp comes
#   updated_at  from one clock rather than from whichever machine ran the code.
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

# The three tasks the API starts life with, as (title, done) pairs.
# No ids: the database assigns those, which is why they are 1, 2, 3.
SEED_TASKS: tuple[tuple[str, int], ...] = (
    ("Read the Week 2 brief", 1),
    ("Build the CRUD API", 0),
    ("Publish it to GitHub", 0),
)

# ORDER BY cannot be a bound parameter - it is part of the query's
# structure, not a value - so the only safe way to let a client choose it
# is to look their choice up in a table of clauses I wrote myself.
SORT_ORDERS: dict[str, str] = {
    "id": "id",
    "title": "title COLLATE NOCASE, id",
    "done": "done, id",
    "created_at": "created_at, id",
}


def database_path() -> Path:
    """Where `tasks.db` lives. Delegates to config so tests can redirect it."""
    return sqlite_path()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, run a transaction, close it again.

    One connection per operation, rather than one shared for the lifetime
    of the process. FastAPI runs these endpoints in a thread pool, and a
    SQLite connection may not be shared across threads - a pool of
    exactly one is the simplest thing that is actually correct.

    `with connection` is a transaction, not a close: it COMMITs when the
    block ends cleanly and ROLLBACKs if an exception escapes.
    """
    connection = sqlite3.connect(database_path())
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def seed_if_empty(connection: sqlite3.Connection) -> None:
    """Insert the example tasks, but only into an empty table."""
    (count,) = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()
    if count:
        return

    connection.executemany(
        "INSERT INTO tasks (title, done) VALUES (?, ?)",
        SEED_TASKS,
    )


def init_db() -> None:
    """Create the table if missing and seed it if empty. Safe to re-run."""
    with connect() as connection:
        connection.executescript(SCHEMA)
        seed_if_empty(connection)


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


def _forget_the_id_counter(connection: sqlite3.Connection) -> None:
    """Reset AUTOINCREMENT's high-water mark, if it has one yet.

    `sqlite_sequence` is created lazily by SQLite the first time an
    AUTOINCREMENT table is written to, so on a database that has never
    had an INSERT it does not exist and querying it is an error.
    """
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'sqlite_sequence'"
    ).fetchone()
    if exists:
        connection.execute("DELETE FROM sqlite_sequence WHERE name = 'tasks'")


class SqliteTaskStore:
    """Reads and writes tasks in a local file. Holds no data of its own."""

    def init(self) -> None:
        """Create the schema and seed it. Called once at startup."""
        init_db()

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
        """Filter, search, sort and paginate - all of it in one statement."""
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
        """Insert a task and return it, id included."""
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
        """Update whichever fields were supplied and return the new row.

        `COALESCE(?, title)` is what makes a partial update one statement
        instead of three: passing NULL keeps the existing value.
        """
        with connect() as connection:
            connection.execute(
                """
                UPDATE tasks
                   SET title      = COALESCE(?, title),
                       done       = COALESCE(?, done),
                       updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                 WHERE id = ?
                """,
                (title, None if done is None else int(done), task.id),
            )
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = ?", (task.id,)
            ).fetchone()
        return _to_task(row)

    def remove(self, task: Task) -> None:
        """Delete a row the route has already confirmed exists."""
        with connect() as connection:
            connection.execute("DELETE FROM tasks WHERE id = ?", (task.id,))

    def stats(self) -> dict[str, int]:
        """Count tasks by state, in the database rather than in Python.

        `SUM(done)` works precisely because done is 0 or 1. On an empty
        table SUM returns NULL rather than 0, hence the COALESCE.
        """
        with connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total, COALESCE(SUM(done), 0) AS done FROM tasks"
            ).fetchone()

        total, done = row["total"], row["done"]
        return {"total": total, "done": done, "open": total - done}

    def reset(self) -> list[Task]:
        """Empty the table and put the three example tasks back."""
        with connect() as connection:
            connection.execute("DELETE FROM tasks")
            _forget_the_id_counter(connection)
            seed_if_empty(connection)
        return self.list_all()
