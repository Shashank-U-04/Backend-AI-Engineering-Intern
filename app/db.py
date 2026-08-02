"""Everything that knows SQLite exists lives in this one file.

Last week the tasks lived in a Python list and died with the process.
This week they live in `tasks.db`, a single file on disk. SQLite is not a
server you install and start - it is a C library that Python already
ships with, reading and writing that file directly. "Connecting" to it
means opening a file.

The rest of the app never imports `sqlite3`. It talks to `store.py`,
which talks to this module. That boundary is the point of the whole
assignment: swapping SQLite for PostgreSQL later means rewriting these
two files and nothing else.
"""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

# Overridable so the test suite can point at a throwaway file instead of
# the real database, and so a container can put it on a mounted volume.
DB_PATH_ENV_VAR = "TASKS_DB_PATH"

# Project root, not the app package: `tasks.db` sits next to README.md
# where anyone poking at the repo will find it.
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "tasks.db"

# `IF NOT EXISTS` is what makes startup idempotent - the app can run this
# on every boot and it only does something the first time.
#
# Column notes, because SQLite is not like other databases:
#   id          INTEGER PRIMARY KEY AUTOINCREMENT - never reuses an id, even
#               after the newest row is deleted. That preserves Week 2's
#               promise that a new task can never inherit a deleted one's
#               identity. Plain INTEGER PRIMARY KEY would recycle it.
#   done        SQLite has no BOOLEAN type. It stores 0 and 1, and the CHECK
#               constraint stops anything else getting in. Converting back to
#               a real bool is `store.py`'s job.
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


def database_path() -> Path:
    """Where `tasks.db` lives.

    Read from the environment on every call rather than once at import
    time, so a test can redirect it after this module is already loaded.
    """
    return Path(os.environ.get(DB_PATH_ENV_VAR) or DEFAULT_DB_PATH)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, run a transaction, close it again.

    One connection per operation, rather than one shared for the lifetime
    of the process. FastAPI runs these endpoints in a thread pool, and a
    SQLite connection may not be shared across threads - a pool of
    exactly one is the simplest thing that is actually correct.

    `with connection` is a transaction, not a close: it COMMITs when the
    block ends cleanly and ROLLBACKs if an exception escapes. The
    `finally` is what actually closes the handle.
    """
    connection = sqlite3.connect(database_path())
    # Rows arrive as tuples by default, so `row[1]` means "title" and
    # every reordered column silently breaks the code. Row objects are
    # indexable by name instead.
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    """Create the table if missing and seed it if empty. Safe to re-run.

    Called once at startup. Running it against an existing database is a
    no-op, which is why restarting the server does not stack up three
    more example tasks every time.
    """
    with connect() as connection:
        connection.executescript(SCHEMA)
        seed_if_empty(connection)


def seed_if_empty(connection: sqlite3.Connection) -> None:
    """Insert the example tasks, but only into an empty table.

    "Only if empty" is doing real work here. Seeding unconditionally
    would re-add the examples on every boot; seeding never would leave a
    fresh clone of the repo with nothing to look at.
    """
    (count,) = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()
    if count:
        return

    connection.executemany(
        "INSERT INTO tasks (title, done) VALUES (?, ?)",
        SEED_TASKS,
    )
