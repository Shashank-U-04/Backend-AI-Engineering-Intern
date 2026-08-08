# How it is built

[← back to the README](../README.md)

```
app/
  main.py         the task endpoints + /stats, /reset, and the OpenAPI metadata
  models.py       Pydantic models — one definition doing validation AND documentation
  repository.py   the interface every storage backend must satisfy
  store.py        picks the backend from one environment variable
  db.py           a three-line dispatcher, kept so main.py did not have to change
  config.py       reads .env — connection strings and keys are not code
  errors.py       one JSON error shape for the whole API
  storage/
    sqlite.py     the SQLite backend (no server needed)
    postgres.py   the Postgres backend (psycopg)
  auth/
    provider.py           the interface an identity provider must satisfy
    supabase_provider.py  the only file that knows Supabase exists
    identity.py           picks the provider — the auth half of store.py
    guard.py              the dependency protected routes depend on
    client.py             builds the SDK client; pings GoTrue at startup
    models.py             credentials, sessions, users — on the wire
    errors.py             auth failures as domain exceptions, mapped to HTTP once
  routers/
    auth.py       /auth/signup, /auth/login, /auth/logout
    public.py     /public/info
    protected.py  /protected/profile, /protected/dashboard
db/
  init.sql        the Postgres schema, in one file
tests/            both storage backends, and auth against a fake provider
docs/             screenshots, the transcripts, the deep-dive notes
ai-version/       Assignment A1 only — AI-generated code, quarantined
scripts/          regenerate the curl transcripts and the SQL exploration
scraper/          Assignment A5 — a separate program, see its own README
```

The auth package repeats the storage layer's shape on purpose: an interface, one
real implementation behind it, and a single line that picks one. That is what lets
the entire route layer be tested with no Supabase project, no credentials and no
network — `tests/fakes.py` is an identity provider that lives in a dictionary, and
FastAPI's `dependency_overrides` swaps it in without the routes being mocked,
patched or modified.

Two files are worth opening if you read nothing else.

**[`app/repository.py`](../app/repository.py)** is the contract. Note what is absent
from it: no `connect`, no `commit`, no cursor, no SQL. A caller cannot tell whether
tasks live in a file, a server, or a dictionary — and that ignorance is what makes
the backend swappable. It is a `Protocol` rather than a base class, so the
implementations inherit from nothing and simply have the right methods.

**[`app/store.py`](../app/store.py)** is the swap, and it is essentially one line:

```python
store = PostgresTaskStore() if DATABASE_URL else SqliteTaskStore()
```

`main.py` still does `from app.store import store` and calls the same eight
methods. It has no idea which object it got and no way to find out without going
looking — so every route, status code and response body is identical either way,
not because I was careful but because there is no code path by which the difference
could reach them.

---

## Decisions worth explaining

1. **A separate `TaskCreate` model from `Task`.** The client never gets to choose
   `id` or `done`. Splitting the input model from the output model makes that a
   rule the framework enforces, not a check I have to remember to write.

2. **Ids come from `AUTOINCREMENT`, not `len()` or `max()`.** With `len()`, deleting
   task 2 from `[1,2,3]` would make the next id `3` — colliding with a task that
   still exists. With `max()+1`, deleting the *newest* task frees its id for reuse,
   so a new task silently inherits a deleted one's identity. A1 solved this with
   a counter it had to maintain by hand; the database now guarantees it, including
   under concurrent inserts, which the counter never really did.

3. **Every value is a bound `?` parameter — never string formatting.** A task titled
   `'); DROP TABLE tasks; --` is stored as that exact text rather than executed.
   There is a test that creates it and then checks the table is still standing.

4. **`ORDER BY` is looked up, not interpolated.** A sort column is part of a query's
   structure, so it cannot be a bound parameter — which makes it the one place
   client input could reach the SQL text. `?sort=` is typed as a fixed set of values
   that FastAPI rejects at the door, and the store still maps it through a dict of
   clauses it wrote itself.

5. **One connection per operation, not one shared for the process.** FastAPI runs
   these endpoints in a thread pool, and a SQLite connection may not be shared
   across threads. A pool of exactly one is the simplest thing that is correct, and
   `with connection:` gives every write a transaction that rolls back on an error.

6. **Errors are handled centrally.** Registering against Starlette's
   `HTTPException` (the parent of FastAPI's) catches routing errors too — otherwise
   a typo'd URL would leak `{"detail": "Not Found"}` and break the promise that
   every error looks the same.

New to the codebase? **[WALKTHROUGH.md](../WALKTHROUGH.md)** explains it file by file.

---

## Why real APIs never return "everything"

`GET /tasks` returns three rows here, so returning everything costs nothing. At
scale, the same endpoint on a table with ten million rows would try to load all ten
million into memory, serialise them to JSON, and push the result down the wire —
one request could exhaust the server's RAM and time out the client that asked for it.

Pagination bounds that cost. `?limit=2&offset=2` makes the response size a function
of what the client asked for rather than of how much data happens to exist, so
response times stay flat as the table grows. That is why `limit` here is capped at
100: a client cannot opt out of the protection.

---

## Deploy

The repo ships ready for any container or Python host.

| Platform | How |
|---|---|
| **Render** | New → Blueprint → point at this repo. [`render.yaml`](../render.yaml) does the rest. |
| **Railway / Heroku** | Detected automatically via [`Procfile`](../Procfile). |
| **Docker anywhere** | `docker build -t task-api . && docker run -p 8000:8000 task-api` |
| **Fly.io / Cloud Run** | Use the [`Dockerfile`](../Dockerfile) — it binds `$PORT` and runs as non-root. |

All of them bind `0.0.0.0:$PORT` and expose `/health` as the health check.

The database needs one thing from the host: **a writable path that outlives the
container.** `TASKS_DB_PATH` sets it — `/data/tasks.db` on a Docker volume,
`/var/data/tasks.db` on Render. Left in the image's own filesystem it would work
perfectly and then be erased on the next deploy, which is the in-memory problem
wearing a different hat.

> **Note on hosting this particular app:** a SQLite file can only be mounted by one
> instance, so scaling to two servers means each gets its own database and they
> silently disagree. Free hosting tiers also rebuild the container on every deploy,
> so a hosted `tasks.db` resets even though a local one does not. Neither is a bug —
> both are the point at which "the database is a file on this machine" stops paying
> for itself, and the answer becomes a database server such as PostgreSQL that
> several instances can share.

---

## AI vs me

> **⚠️ This section is a scaffold and is not finished.**
> The AI-rematch stage asks for *my* prompt and *my* review of the AI's output. The
> comparison below is factual and reproducible, but the reflection questions are
> mine to answer and are intentionally left blank rather than filled in with words I
> did not write.

The AI-generated implementation is quarantined in [`ai-version/`](../ai-version/) and
is **not** imported by the real app. The hand-built code in `app/` is untouched.

- The prompt used: [`ai-version/PROMPT.md`](../ai-version/PROMPT.md)
- The differences found by running both: [`ai-version/COMPARISON.md`](../ai-version/COMPARISON.md)

Diff the two implementations yourself:

```bash
git diff --no-index app/main.py ai-version/main.py
```

**To finish this section**, answer the three questions in
[`ai-version/COMPARISON.md`](../ai-version/COMPARISON.md):
what the AI did better, what it got wrong, and what my prompt failed to specify.
