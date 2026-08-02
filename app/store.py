"""Picks the storage backend. This is the "one file" the swap changes.

The assignment's claim is that switching from one database to another
should touch a single place. This is that place, and it is worth reading
in full because there is almost nothing to it:

    store = PostgresTaskStore() if DATABASE_URL else SqliteTaskStore()

`main.py` still does `from app.store import store` and calls the same
eight methods. It has no idea which object it got, and no way to find out
without going looking. Every route, status code and response body is
identical either way - not because I was careful, but because there is no
code path by which the difference could reach them.

Why keep both rather than delete SQLite? Two practical reasons and one
honest one:

* `pytest` and CI run the whole suite with no database server, because
  the SQLite backend needs none.
* Running the API without Docker still works, which keeps `uvicorn
  app.main:app` a true one-command start.
* And an interface with one implementation is a claim, not a proof. Two
  implementations passing the same tests is the proof.
"""

from app.config import backend_name, database_url
from app.repository import TaskRepository


def build_store() -> TaskRepository:
    """Construct the backend the environment asks for.

    Imports happen inside the branches on purpose: someone running the
    SQLite backend should not need `psycopg` installed to start the app,
    and vice versa.
    """
    if database_url():
        from app.storage.postgres import PostgresTaskStore

        return PostgresTaskStore()

    from app.storage.sqlite import SqliteTaskStore

    return SqliteTaskStore()


# One store shared by the whole process - a stateless gateway to a
# database, not the data itself.
store: TaskRepository = build_store()

# Exposed so /health and the startup log can say which one is live. When a
# claim like "it is really talking to Postgres" matters, being able to ask
# the running app beats reading the compose file and assuming.
active_backend = backend_name()
