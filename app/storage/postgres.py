"""The Postgres backend.

Same methods as `storage/sqlite.py`, same return types, same behaviour as
far as any caller can tell. Everything different about it is dialect, and
this file is where that difference is allowed to live:

| | SQLite | Postgres |
|---|---|---|
| Placeholder | `?` | `%s` |
| `done` | INTEGER 0/1 | a real `BOOLEAN` |
| Ids | `AUTOINCREMENT` | `GENERATED ALWAYS AS IDENTITY` |
| Case-insensitive search | `LIKE` (ASCII only) | `ILIKE` |
| Alphabetical sort | `COLLATE NOCASE` | `LOWER(title)` |
| "no limit" | `LIMIT -1` | `LIMIT NULL` |
| Emptying a table | `DELETE` + fix `sqlite_sequence` | `TRUNCATE ... RESTART IDENTITY` |

None of those leak past this module, which is the entire argument for
having an interface: the routes were written against SQLite and run
against Postgres unmodified.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from app.config import PROJECT_ROOT, database_url
from app.models import Task
from app.repository import DEFAULT_SORT

# The schema lives in one SQL file, not in a Python string. Postgres runs
# it itself the first time the container's volume is empty (it is mounted
# into /docker-entrypoint-initdb.d by docker-compose), and the app runs
# the same file at startup so that pointing it at an already-existing
# database still works. Both paths are safe because the file is written
# to be idempotent.
INIT_SQL = PROJECT_ROOT / "db" / "init.sql"

SEED_TASKS: tuple[tuple[str, bool], ...] = (
    ("Read the Week 2 brief", True),
    ("Build the CRUD API", False),
    ("Publish it to GitHub", False),
)

# Same lookup-table trick as the SQLite backend: ORDER BY is query
# structure rather than a value, so it can never be a bound parameter and
# client input must be mapped through clauses the server wrote.
SORT_ORDERS: dict[str, str] = {
    "id": "id",
    "title": "LOWER(title), id",
    "done": "done, id",
    "created_at": "created_at, id",
}


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    """Open a connection, run a transaction, close it again.

    psycopg's connection context manager commits when the block ends
    cleanly, rolls back if an exception escapes, and closes either way.

    One connection per operation, mirroring the SQLite backend. Honest
    note: for Postgres this is the lazy choice - each call pays a TCP
    handshake and authentication, which a connection pool would amortise.
    At this scale it costs milliseconds nobody will notice, and it keeps
    the backend stateless, so there is no pool to open and close in the
    app's lifespan. A real deployment would use `psycopg_pool`.
    """
    url = database_url()
    if url is None:  # pragma: no cover - guarded by store.py's choice
        raise RuntimeError("DATABASE_URL is not set; cannot use the Postgres backend")

    with psycopg.connect(url, row_factory=dict_row) as connection:
        yield connection


def _to_task(row: dict) -> Task:
    """Turn one row into the Task the API promises.

    `done` arrives as a real Python bool here - psycopg maps Postgres
    BOOLEAN directly - so unlike SQLite there is nothing to convert. The
    function stays anyway, because the API contract should be built in one
    identifiable place in every backend rather than assumed.
    """
    return Task(id=row["id"], title=row["title"], done=row["done"])


def _like_pattern(search: str) -> str:
    """Wrap a search term in wildcards, escaping the ones it contains."""
    escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def seed_if_empty(connection: psycopg.Connection) -> None:
    """Insert the example tasks, but only into an empty table."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS count FROM tasks")
        row = cursor.fetchone()
        if row and row["count"]:
            return

        cursor.executemany(
            "INSERT INTO tasks (title, done) VALUES (%s, %s)",
            SEED_TASKS,
        )


class PostgresTaskStore:
    """Reads and writes tasks in a Postgres server. Holds no data of its own."""

    def init(self) -> None:
        """Apply the schema file and seed the table. Safe to re-run."""
        statements = INIT_SQL.read_text(encoding="utf-8")
        with connect() as connection:
            connection.execute(statements)
            seed_if_empty(connection)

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
            # No int() cast here: the column is a real boolean.
            conditions.append("done = %s")
            parameters.append(done)

        if search and search.strip():
            # ILIKE rather than LIKE. SQLite's LIKE is already
            # case-insensitive for ASCII; Postgres' is not, so the
            # case-insensitivity the API promises has to be asked for.
            conditions.append(r"title ILIKE %s ESCAPE '\'")
            parameters.append(_like_pattern(search.strip()))

        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        order = SORT_ORDERS.get(sort, SORT_ORDERS[DEFAULT_SORT])

        # Postgres reads LIMIT NULL as "no limit", so None is passed
        # straight through where SQLite needed the magic value -1.
        parameters += [limit, offset]

        with connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM tasks{where} ORDER BY {order} LIMIT %s OFFSET %s",
                parameters,
            ).fetchall()
        return [_to_task(row) for row in rows]

    def get(self, task_id: int) -> Task | None:
        """Return one task, or None when no row carries that id."""
        with connect() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE id = %s", (task_id,)
            ).fetchone()
        return _to_task(row) if row else None

    def add(self, title: str) -> Task:
        """Insert a task and return it, id included.

        `RETURNING *` hands back the stored row from the INSERT itself -
        one round trip instead of the insert-then-select the SQLite
        backend has to do, and no window in which another transaction
        could change the row in between.
        """
        with connect() as connection:
            row = connection.execute(
                "INSERT INTO tasks (title) VALUES (%s) RETURNING *",
                (title,),
            ).fetchone()
        return _to_task(row)

    def replace(self, task: Task, title: str | None, done: bool | None) -> Task:
        """Update whichever fields were supplied and return the new row."""
        with connect() as connection:
            row = connection.execute(
                """
                UPDATE tasks
                   SET title      = COALESCE(%s, title),
                       done       = COALESCE(%s, done),
                       updated_at = now()
                 WHERE id = %s
             RETURNING *
                """,
                (title, done, task.id),
            ).fetchone()
        return _to_task(row)

    def remove(self, task: Task) -> None:
        """Delete a row the route has already confirmed exists."""
        with connect() as connection:
            connection.execute("DELETE FROM tasks WHERE id = %s", (task.id,))

    def stats(self) -> dict[str, int]:
        """Count tasks by state, in the database rather than in Python.

        `COUNT(*) FILTER (WHERE done)` is the Postgres way to count a
        subset in the same pass. SQLite has to `SUM` a 0/1 column instead,
        which only works because its booleans are integers.
        """
        with connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*)                        AS total,
                       COUNT(*) FILTER (WHERE done)    AS done
                  FROM tasks
                """
            ).fetchone()

        total, done = int(row["total"]), int(row["done"])
        return {"total": total, "done": done, "open": total - done}

    def reset(self) -> list[Task]:
        """Empty the table and put the three example tasks back.

        `RESTART IDENTITY` is the equivalent of the `sqlite_sequence`
        surgery the other backend needs: without it the identity counter
        keeps climbing and the reseeded examples would start at id 7.
        """
        with connect() as connection:
            connection.execute("TRUNCATE tasks RESTART IDENTITY")
            seed_if_empty(connection)
        return self.list_all()
