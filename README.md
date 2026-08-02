# Task API — a CRUD to-do API in FastAPI

[![CI](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml/badge.svg)](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small REST API that manages a to-do list — create, read, update and delete tasks —
with interactive Swagger documentation at `/docs` and a **SQLite** database behind it.

Built for **FlyRank Internship · Backend AI Engineering**
· Week 2 · Assignment BE-01 (CRUD)
· Week 3 · Assignment A1 (database).

Week 3 replaced the in-memory list with a real database. **Not one endpoint
changed.** Same URLs, same request bodies, same responses, same status codes — the
entire Week 2 test suite still passes, unedited. The only difference a client can
observe is that the data is [still there after a restart](#the-mortality-experiment).

---

## Contents

- [Quick start](#quick-start) · [Endpoints](#endpoints) · [Status codes](#status-codes)
- [**The database**](#the-database) · [Exploring it with SQL](#exploring-it-with-sql)
- [Swagger UI](#swagger-ui) · [curl output](#curl--i-output) · [Tests](#tests)
- [How it is built](#how-it-is-built) · [Deploy](#deploy)
- [The mortality experiment](#the-mortality-experiment) · [Why real APIs paginate](#why-real-apis-never-return-everything)
- [AI vs me](#ai-vs-me-stage-7)

---

## Quick start

You need **Python 3.11+**. From the project root:

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
```

That is the one documented command. The API is now at **http://localhost:8000**
and the interactive docs at **http://localhost:8000/docs**.

There is no database to install, create or migrate. On first run the app creates
`tasks.db` next to this README and inserts three example tasks; on every run after
that it finds the file already there and leaves it alone.

<details>
<summary>Prefer an isolated virtual environment? (recommended)</summary>

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
uvicorn app.main:app --reload
```

</details>

<details>
<summary>Or run it with Docker</summary>

```bash
docker build -t task-api .
docker run -p 8000:8000 task-api
```

</details>

Check it is alive:

```bash
curl -i http://localhost:8000/health
```

---

## Endpoints

Base URL: `http://localhost:8000`

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| `GET` | `/` | Describe the API | `200` | — |
| `GET` | `/health` | Liveness probe | `200` | — |
| `GET` | `/tasks` | List tasks (filter, search, paginate) | `200` | `400` bad query |
| `GET` | `/tasks/{id}` | Get one task | `200` | `404` unknown id |
| `POST` | `/tasks` | Create a task | `201` | `400` invalid body |
| `PUT` | `/tasks/{id}` | Update a task | `200` | `400` invalid body · `404` unknown id |
| `DELETE` | `/tasks/{id}` | Delete a task | `204` | `404` unknown id |
| `GET` | `/stats` | Count tasks by state | `200` | — |
| `POST` | `/reset` | Restore the 3 seed tasks | `200` | — |

### Query parameters on `GET /tasks`

| Parameter | Type | Meaning | Example |
|---|---|---|---|
| `done` | boolean | Only finished or only unfinished tasks | `/tasks?done=true` |
| `search` | string | Titles containing this text (case-insensitive) | `/tasks?search=milk` |
| `limit` | integer 1–100 | Maximum number returned | `/tasks?limit=2` |
| `offset` | integer ≥ 0 | How many to skip first | `/tasks?limit=2&offset=2` |
| `sort` | `id` · `title` · `done` · `created_at` | Which column to order by | `/tasks?sort=title` |

Filters apply **before** paging, so `?done=false&limit=1` means "the first unfinished
task", not "the first task, if it happens to be unfinished".

All five are now a single SQL statement rather than four passes over a list — see
[How it is built](#how-it-is-built).

### The task object

```json
{ "id": 1, "title": "Read the Week 2 brief", "done": true }
```

`id` and `done` are owned by the server. A client that POSTs its own `id` is
politely ignored — new tasks always start at the next id with `done: false`.

The row behind that object has two more columns, `created_at` and `updated_at`,
which the API deliberately does **not** return. Storing more than you publish is
normal: adding a column costs nothing, while adding a field to a response is a
change every existing client has to cope with.

---

## Status codes

| Code | When | Body |
|---|---|---|
| `200 OK` | Successful read or update | The resource |
| `201 Created` | `POST /tasks` succeeded | The new task, including its id |
| `204 No Content` | `DELETE` succeeded | *(empty by design)* |
| `400 Bad Request` | Missing/blank title, empty update body, bad query param | `{"error": "..."}` |
| `404 Not Found` | No task with that id | `{"error": "Task 99 not found"}` |

**Every** error in this API — including unknown routes and wrong HTTP methods —
returns the same `{"error": "..."}` envelope. FastAPI's default is `{"detail": ...}`
with `422` for validation failures; both are reshaped centrally in
[`app/errors.py`](app/errors.py) so no route handler has to remember it.

---

## The database

### Why SQLite

The assignment specified it, and for this application it is also the right answer.

SQLite is not a server. It is a C library that reads and writes a single file, and
Python already ships with it — `import sqlite3` and you are done. That means:

- **Nothing to install and nothing to run.** No service, no port, no user accounts,
  no connection string, no Docker container for the database. `pip install` and
  `uvicorn` is still the whole setup, which is why the Quick start above did not
  grow a single step.
- **Nothing to configure before the first request.** The app creates the file and
  the schema itself on startup. Someone cloning this repo gets a working database
  without reading a word about databases.
- **It is real SQL.** Not a toy: the same `SELECT`, `INSERT`, `UPDATE`, `DELETE`,
  `WHERE`, `COUNT`, `LIKE` and `ORDER BY` that PostgreSQL speaks. Everything
  learned here transfers.

What it costs, honestly: the database is a file, so it lives on exactly one
machine's disk. One writer at a time, and no way for two API instances to share it.
That limit does not bind on a to-do list one person runs locally — and the day it
does, the fix is to rewrite `app/db.py` and `app/store.py`, because nothing else in
the codebase knows SQLite exists.

### Where the file lives

| | Path | Notes |
|---|---|---|
| Local | `tasks.db` in the project root, next to this README | Created on first run |
| Override | wherever `TASKS_DB_PATH` points | Used by the tests and by Docker |
| Docker | `/data/tasks.db` on a volume | The image's own filesystem dies with the container |
| Tests | a fresh file per test, in pytest's `tmp_path` | No test can touch your real data |

`tasks.db` is **gitignored**. It is generated, not source, and committing it would
hand everyone who clones the repo a copy of my tasks.

### The schema

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
```

Four decisions in five lines:

1. **`IF NOT EXISTS`** is what makes startup safe to repeat. The app runs this on
   every boot and it only does something the first time.
2. **`AUTOINCREMENT`**, not plain `INTEGER PRIMARY KEY`. Plain hands out
   `max(id) + 1`, so deleting the newest task frees its id and the next insert
   quietly inherits a deleted task's identity. `AUTOINCREMENT` never reuses one —
   the same guarantee Week 2 made with a counter, now enforced by the database.
3. **`done` is an INTEGER.** SQLite has no boolean type; it stores `1` and `0`. The
   `CHECK` constraint stops anything else getting in, and converting back to a real
   `true`/`false` happens in exactly one place, `_to_task()` in `app/store.py`.
4. **The timestamps default from the database clock**, not from Python, so they come
   from one clock rather than from whichever machine happened to run the code.

Seeding is `INSERT` only **if the table is empty** — so restarting the server five
times still leaves exactly three example tasks. (Delete every task and restart and
the examples do come back. That is the rule the assignment asks for, and it is what
makes `POST /reset` a three-line function.)

### Exploring it with SQL

Open `tasks.db` in any SQLite viewer — [DB Browser for SQLite](https://sqlitebrowser.org)
is the usual choice, and [sqliteviewer.app](https://sqliteviewer.app) needs no
install and never uploads the file anywhere:

![The tasks table open in a SQLite viewer, showing three rows with id, title, done, created_at and updated_at columns](docs/sqlite-viewer.jpg)

Two things are visible there that the JSON never shows: `done` really is stored as
`1` and `0`, and every row carries the two timestamps. There is also a second table,
`sqlite_sequence` — that is SQLite remembering the highest id it has ever issued, so
that `AUTOINCREMENT` never hands the same one out twice.

One of the queries run against it:

```sql
UPDATE tasks SET done = 1;
```

Then, immediately, without restarting or telling the API anything:

```console
$ curl -s localhost:8000/tasks
{"id": 1, "title": "Read the Week 2 brief", "done": true}
{"id": 2, "title": "Build the CRUD API", "done": true}
{"id": 3, "title": "Publish it to GitHub", "done": true}
```

That is the whole idea in one screenshot's worth of space. The API was not
notified and did not need to be, because it keeps no copy of anything — it reads
the file on every request. Change the data behind its back and it simply reports
what is there now.

**[→ The full exploration](docs/sql-exploration.md)** runs all five of the
assignment's queries and shows what the API returned after each one. It is
generated, not hand-written: `python scripts/sql_exploration.py` executes every
statement for real and records the output.

---

## Swagger UI

Open **http://localhost:8000/docs** while the server is running. FastAPI generates
the OpenAPI spec from the type hints and docstrings in the code, so the
documentation cannot drift from the implementation — it *is* the implementation.

![Swagger UI listing every endpoint](docs/swagger-ui.jpg)

The full CRUD cycle works from the "Try it out" button — no curl required:

![Try it out returning 201 Created](docs/swagger-try-it-out.jpg)

The raw spec is at http://localhost:8000/openapi.json.

---

## `curl -i` output

Creating a task, captured live:

```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title":"Buy milk"}'
HTTP/1.1 201 Created
date: Wed, 29 Jul 2026 09:52:17 GMT
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

And the two failure cases that prove the server does not trust the client:

```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{}'
HTTP/1.1 400 Bad Request
content-type: application/json

{"error":"Field 'title': Field required"}

$ curl -i -s http://localhost:8000/tasks/99
HTTP/1.1 404 Not Found
content-type: application/json

{"error":"Task 99 not found"}
```

**[→ Full 17-request transcript](docs/curl-transcript.md)** covering the whole CRUD
cycle, every error case, and the extras. Regenerate it any time with
`bash scripts/curl-transcript.sh`.

It was recaptured against the SQLite version, and `git diff` on it comes back
empty apart from the `date:` headers and the newly added sort request — every
status line, header and body is byte-identical to what the in-memory version
produced. That is the strongest evidence in the repo that the database changed
nothing a client can see.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

67 tests, 99% coverage. The suite enforces a floor of 80% and fails below it.

```
67 passed
TOTAL  202 stmts   1 miss   99%
```

Tests are grouped by the stage that introduced them: `test_meta.py`,
`test_read.py`, `test_create.py`, `test_update_delete.py`, `test_extras.py`,
plus `test_database.py` and `test_persistence.py` from Week 3.

Two things about the suite are worth more than the number:

- **The Week 2 tests were not edited.** Every one of them was written against a
  Python list, and every one of them passes against SQLite. That is the assignment's
  claim — "only the implementation changed" — checked rather than asserted.
- **Each test gets its own database file** in a temporary directory, so there is no
  shared state left to leak between them and no `reset()` call to remember. Stricter
  isolation than Week 2 had, and it means the suite can never touch your real
  `tasks.db`.

CI runs the suite on Python 3.11, 3.12 and 3.13, plus a smoke job that starts the
real server and asserts every status code in the CRUD cycle.

---

## How it is built

```
app/
  main.py     the five task endpoints + /stats, /reset, and the OpenAPI metadata
  models.py   Pydantic models — one definition doing validation AND documentation
  store.py    every SQL statement in the project, behind the same class as Week 2
  db.py       the only file that imports sqlite3: connections, schema, seeding
  errors.py   one JSON error shape for the whole API
tests/        67 tests, one file per stage
docs/         screenshots, the curl transcript, the SQL exploration
ai-version/   Week 2 Stage 7 only — AI-generated code, quarantined from the real app
scripts/      regenerate the curl transcript and the SQL exploration
```

The layering is the point of this week:

```
main.py    knows about HTTP.        Never imports sqlite3.
store.py   knows about SQL.         Never imports fastapi.
db.py      knows about the file.    Never imports either.
```

Swapping SQLite for PostgreSQL means rewriting the bottom two rows. `main.py` — every
URL, status code and response shape — would not change, which is precisely what
happened this week in reverse: replacing a Python list with a database changed
`main.py` by three lines (an import, a startup hook, and one new query parameter).

Decisions worth explaining:

1. **A separate `TaskCreate` model from `Task`.** The client never gets to choose
   `id` or `done`. Splitting the input model from the output model makes that a
   rule the framework enforces, not a check I have to remember to write.

2. **Ids come from `AUTOINCREMENT`, not `len()` or `max()`.** With `len()`, deleting
   task 2 from `[1,2,3]` would make the next id `3` — colliding with a task that
   still exists. With `max()+1`, deleting the *newest* task frees its id for reuse,
   so a new task silently inherits a deleted one's identity. Week 2 solved this with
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

New to the codebase? **[WALKTHROUGH.md](WALKTHROUGH.md)** explains it file by file.

---

## Deploy

The repo ships ready for any container or Python host.

| Platform | How |
|---|---|
| **Render** | New → Blueprint → point at this repo. [`render.yaml`](render.yaml) does the rest. |
| **Railway / Heroku** | Detected automatically via [`Procfile`](Procfile). |
| **Docker anywhere** | `docker build -t task-api . && docker run -p 8000:8000 task-api` |
| **Fly.io / Cloud Run** | Use the [`Dockerfile`](Dockerfile) — it binds `$PORT` and runs as non-root. |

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

## The mortality experiment

The same experiment, run in both weeks. Create a few tasks, delete one, stop the
server, start it again, then `GET /tasks`.

| | Week 2 — Python list | Week 3 — SQLite |
|---|---|---|
| Tasks I created | **gone** | still there |
| The task I deleted | **back from the dead** | still gone |
| Ids | restarted at 4 | carry on where they left off |
| What `GET /tasks` returned | the three seed tasks | exactly what I left |

**Why it happened in Week 2:** the list lived in the Python process's memory.
Stopping the process freed that memory, and starting a new one re-ran `store.py`
from scratch, rebuilding the list from `SEED_TASKS`. Nothing was ever written
anywhere that outlived the process — so of course the deleted task came back. It
had never really been deleted; the whole list was just being retyped from source
code on every boot.

**Why it does not happen now:** every write goes to a file before the request
finishes, and startup does `CREATE TABLE IF NOT EXISTS` plus `INSERT` *only if the
table is empty*. There is nothing left that rebuilds state from source code.

The API that a client talks to is byte-for-byte identical in both columns. That is
the lesson: **an API describes what your application does; a database describes
where it keeps things.** Clients depend on the first and are entitled to know
nothing about the second.

Both behaviours are pinned by tests — `tests/test_persistence.py` asserts a created
task, an update and a delete all survive a "restart", where a restart means throwing
away the client and building a new one against the same file.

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

## AI vs me (Stage 7)

> **⚠️ This section is a scaffold and is not finished.**
> Stage 7 asks for *my* prompt and *my* review of the AI's output. The comparison
> below is factual and reproducible, but the reflection questions are mine to
> answer and are intentionally left blank rather than filled in with words I did
> not write.

The AI-generated implementation is quarantined in [`ai-version/`](ai-version/) and
is **not** imported by the real app. The hand-built code in `app/` is untouched.

- The prompt used: [`ai-version/PROMPT.md`](ai-version/PROMPT.md)
- The differences found by running both: [`ai-version/COMPARISON.md`](ai-version/COMPARISON.md)

Diff the two implementations yourself:

```bash
git diff --no-index app/main.py ai-version/main.py
```

**To finish this section**, answer the three questions in
[`ai-version/COMPARISON.md`](ai-version/COMPARISON.md):
what the AI did better, what it got wrong, and what my prompt failed to specify.

---

## Assignment checklist

### Week 3 · A1 — connecting the CRUD to a database

| Requirement | Status |
|---|---|
| Same CRUD endpoints as Assignment 1 | ✅ untouched — the Week 2 test suite passes unedited |
| Tasks stored in SQLite, not memory | ✅ `tasks.db`, all SQL in `app/store.py` |
| Data survives server restarts | ✅ [proved above](#the-mortality-experiment) + `tests/test_persistence.py` |
| Database created automatically if missing | ✅ on startup, via `app/db.py` |
| `tasks` table created automatically if missing | ✅ `CREATE TABLE IF NOT EXISTS` |
| Three example tasks inserted only on first run | ✅ seed-only-when-empty, tested across five restarts |
| CRUD operations use SQL queries | ✅ `SELECT` / `INSERT` / `UPDATE` / `DELETE` |
| Unknown ids return 404, invalid requests 400 | ✅ unchanged from Week 2 |
| Public repo, README, database screenshot | ✅ [above](#exploring-it-with-sql) |
| *Extra:* search with `LIKE` | ✅ `/tasks?search=milk`, wildcards escaped |
| *Extra:* filter with `WHERE` | ✅ `/tasks?done=true` |
| *Extra:* sort alphabetically | ✅ `/tasks?sort=title`, `COLLATE NOCASE` |
| *Extra:* statistics with `COUNT()` | ✅ `/stats` counts in SQL, not Python |
| *Extra:* `created_at` / `updated_at` | ✅ stored and maintained; deliberately not exposed |

### Week 2 · BE-01 — the CRUD API

| Requirement | Status |
|---|---|
| Server starts with one documented command | ✅ `pip install -r requirements.txt && uvicorn app.main:app --reload` |
| Full CRUD | ✅ 5 task endpoints |
| Correct status codes with JSON errors | ✅ 200 / 201 / 204 / 400 / 404, all `{"error": ...}` |
| `POST` and `PUT` validate input | ✅ missing, blank, wrong-type and over-long titles → 400 |
| Swagger UI at `/docs`, Try it out works | ✅ [screenshots above](#swagger-ui) |
| Public repo, ≥6 commits, README with endpoint table, curl output, screenshot | ✅ one commit per stage |
| *Stretch:* pagination + why | ✅ [above](#why-real-apis-never-return-everything) |
| *Stretch:* Stage 7 AI rematch | ⏳ scaffolded, reflection pending |

---

## Licence

[MIT](LICENSE) © Shashank U
