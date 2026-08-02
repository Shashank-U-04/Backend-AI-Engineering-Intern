"""Schema setup, delegated to whichever backend is active.

This module used to *be* the SQLite layer. It is now four lines of
dispatch, and that shrinking is the story of this assignment: the
database-specific code moved into `storage/`, and what is left is an
instruction with no opinion about who carries it out.

`main.py` still calls `init_db()` at startup and has not changed.
"""

from app.store import store


def init_db() -> None:
    """Create the schema if missing and seed it if empty.

    Idempotent by contract - every backend implementing `TaskRepository`
    promises this is safe to run on every boot, so the app can call it
    unconditionally at startup and stop caring whether the database is
    brand new or three months old.
    """
    store.init()
