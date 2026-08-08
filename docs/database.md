# The database, the stack, and the evidence

[← back to the README](../README.md)

Storage has been swapped twice — a Python list, then a SQLite file, then a Postgres
server — without the API noticing. This is the long version of how, and the proof
that it held.

---

## Running the stack

```bash
cp .env.example .env     # once
docker compose up
```

That is the whole thing. It starts three containers — the API on
**http://localhost:8000**, Postgres on **5432**, and a [Redis](#redis-present-but-deliberately-idle)
that nothing reads from yet — creates the schema, seeds the three example tasks, and
puts the data on a volume that outlives all of them.

Before this assignment, "run the project" meant: install Python, install the
dependencies, install a database server, create a role, create a database, apply a
schema, then start the app. It is now three words, and they are the same three
words on any machine with Docker.

| | |
|---|---|
| `docker compose up` | Start everything. Add `-d` to get your terminal back. |
| `docker compose down` | Stop and delete the containers. **The data survives** — it is on a volume. |
| `docker compose down -v` | Also delete the volume. *This is the one that loses your data.* |
| `docker compose logs -f app` | Follow the API logs. |
| `docker compose exec db psql -U taskuser -d tasks` | A SQL prompt inside the database. |

---

## Configuration lives in `.env`, not in the code

`.env` is **gitignored**. [`.env.example`](../.env.example) is committed with the same
keys and throwaway values, so a clone can see what to set without being handed my
credentials. The shape of the configuration is public; the values are not.

One variable decides everything:

```bash
DATABASE_URL=postgresql://taskuser:taskpass@db:5432/tasks
```

Set it and the app talks to Postgres. Leave it unset and it falls back to the
SQLite file from the previous assignment, which needs no server at all — which is
why `uvicorn app.main:app` still works with no Docker anywhere, and why the test
suite can run in CI without a database.

> The password in `.env.example` is a throwaway for a database that only ever
> listens on a local Docker network. It would be indefensible in production, where
> these would come from a secret manager and never touch a file. The habit worth
> keeping is the one the file demonstrates: **the application reads its credentials
> from the environment and has no idea what they are.**

### Why the app waits for the database

`depends_on` alone would not be enough. Postgres accepts TCP connections for a
moment before it will answer queries, so the app can win that race, fail its first
connection and exit. The compose file gives the database a `pg_isready`
healthcheck and makes the app wait for `condition: service_healthy` — "started" is
not "ready".

---

## What changed, and what did not

The assignment asks me to say this honestly, so here it is, checked rather than
asserted:

```bash
$ git diff <the SQLite assignment>..HEAD --stat -- app/main.py app/models.py app/errors.py
$                                     # no output: not one line changed
```

| | Status |
|---|---|
| `app/main.py` — every route, status code, response shape | **untouched** |
| `app/models.py` — the Task/TaskCreate/TaskUpdate contract | **untouched** |
| `app/errors.py` — the `{"error": ...}` envelope | **untouched** |
| `app/store.py` | rewritten — but into *four lines that pick a backend* |
| `app/repository.py`, `app/storage/`, `app/config.py`, `db/init.sql` | new |

**The honest caveats**, because "nothing changed" is never quite true:

1. **`app/db.py` still exists but is now a three-line dispatcher.** It used to hold
   the SQLite schema and connection logic; that moved to `app/storage/sqlite.py`.
   It survives as a facade purely so `main.py`'s `from app.db import init_db` line
   did not have to change. That is a deliberate choice to make the "routes
   unchanged" claim literal rather than approximate — a reviewer is entitled to
   call it a thin shim, and it is.
2. **The old SQLite backend was kept, not deleted.** The assignment says "swap it
   in", and Postgres *is* what runs. But an interface with one implementation is a
   claim, not a proof; two implementations passing the same tests is the proof.
   It also keeps CI runnable without a database and keeps `uvicorn` a true
   one-command start.
3. **Tests did change** — a fixture had to start resetting the database between
   tests. Not a change to the service, and worth reading about
   [below](#the-bug-the-second-backend-found).

The layering that made this cheap was built in the previous assignment:

```
main.py    knows about HTTP.        Never imports a database driver.
store.py   picks a backend.         Four lines.
storage/   knows about SQL.         Never imports fastapi.
```

---

## Proving persistence

The requirement is that data survives an app **and** container restart, and that
the README says how I checked. I checked it from a genuinely clean slate — the
transcript below is real output, condensed:

```console
$ docker compose down -v          # destroy everything, volume included
$ docker compose up -d
backend in container : postgres
seeded tasks         : [1 "Read the Week 2 brief", 2 "Build the CRUD API", 3 "Publish it to GitHub"]
identity sequence    : 3

$ curl -X POST .../tasks -d '{"title":"Survives the container"}'   -> {"id":4,...}
$ curl -X POST .../tasks -d '{"title":"Also survives"}'            -> {"id":5,...}
$ curl -X DELETE .../tasks/2                                       -> 204

# 1. restart the APP container only
$ docker compose restart app
   -> ids 1, 3, 4, 5.  Both new rows there, the deleted one still gone.

# 2. destroy BOTH containers, keep the volume
$ docker compose down            # containers now running: 0
$ docker compose up -d
   -> ids 1, 3, 4, 5.  Identical.
$ curl -i .../tasks/2            -> 404      (deleted before the restart, still deleted)

# 3. the control: remove the volume too
$ docker compose down -v && docker compose up -d
   -> ids 1, 2, 3.  Back to the seed data.
```

Step 3 is the part that makes the other two mean anything. Without it, "the data
was still there" could have been the app caching, the seed logic re-running, or me
reading a stale response. Deleting the volume and watching the data vanish proves
the volume is what was holding it.

Two further details from that run:

- **`docker compose exec app python -c "from app.store import active_backend"`**
  reports `postgres`, so the API really is on the server and not silently on its
  SQLite fallback. Asked of the container rather than of the API, because no route
  was given a "which database am I on" field just to make this convenient.
- **`psql` shows the real schema** — `done` is a genuine `boolean`, `id` is
  `generated always as identity`, timestamps are `timestamp with time zone`, and
  both indexes from `db/init.sql` exist.

All of this also runs in CI on every push: a job brings the stack up, writes a row,
runs `docker compose down`, brings it back and asserts the row is still there.

---

## Redis: present, but deliberately idle

The stack runs a third container, `cache`, and the app can talk to it:

```console
$ docker compose exec app python -c "from app.cache import describe; print(describe())"
redis: PONG from redis://cache:6379/0 (server 7.4.10)
```

That ping is **all** it does, and the restraint is the point. A cache that
nothing reads is worse than no cache: it is a service to run, a failure mode to
handle and a source of stale answers, in exchange for nothing. W4 is where caching
earns its place, and writing read-through logic now — before there is a slow query
to make fast — would be guessing at a design.

So [`app/cache.py`](../app/cache.py) is not imported by `main.py`. No route touches
Redis, and the API behaves identically whether Redis is running or not:

```console
$ docker compose stop cache
$ curl -o /dev/null -w '%{http_code}' localhost:8000/tasks
200
```

There is a test asserting exactly that, and CI stops the container and re-checks on
every push — because "the cache is optional" is a claim that quietly stops being
true the first time someone imports it into a route.

Two smaller decisions worth naming:

- **`cache` has no volume**, deliberately, in contrast to `db`. A cache is by
  definition data you can afford to lose; if losing it were a problem it would be a
  database.
- **`ping()` returns `False` rather than raising** when Redis is missing or down.
  Unset means "this feature is off", not "crash on startup" — treating a missing
  optional dependency as fatal is how an optional dependency quietly becomes a
  required one.

---

## Does the index actually help?

`db/init.sql` builds two indexes. The stretch goal asks whether they earn their
keep, so I seeded the table to **200,003 rows** and measured with
`EXPLAIN ANALYZE`.

Finding a task by title — the shape behind `GET /tasks?search=`:

| | Plan | Rows examined | Time |
|---|---|---|---|
| Without `tasks_title_lower_idx` | Parallel Seq Scan | 200,002 | **70.035 ms** |
| With it | Index Scan | 1 | **0.118 ms** |

Roughly **590× faster**, and the gap widens as the table grows — a sequential scan
is O(n) where the index lookup is O(log n). At three rows, which is this table's
normal size, the index would have been pure overhead. "Add an index" is not a
virtue, it is a trade that only pays at scale.

The second index is more interesting, because **Postgres refuses to use it**.
`tasks_done_idx` exists, and filtering on `done = true` still does a sequential
scan — correctly, since half the rows match, and reading most of an index and then
most of the table is worse than just reading the table. An index earns its place
through selectivity, and a boolean that splits a table 50/50 has almost none.

And the result that undercuts both: the same filter *as the API actually issues
it*, with `ORDER BY id LIMIT 20`, runs in **0.115 ms** using nothing but the
primary key. The `LIMIT` did more than either index, because it changed the work
from a function of how much data exists into a function of how much the client
asked for — which is [the pagination argument](design-notes.md#why-real-apis-never-return-everything)
restated as a query plan.

**[→ Full EXPLAIN ANALYZE output](explain-analyze.md)**, including which of
the two indexes I would actually keep.

---

## Why SQLite

The assignment specified it, and for this application it is also the right answer.

SQLite is not a server. It is a C library that reads and writes a single file, and
Python already ships with it — `import sqlite3` and you are done. That means:

- **Nothing to install and nothing to run.** No service, no port, no user accounts,
  no connection string, no Docker container for the database. `pip install` and
  `uvicorn` is still the whole setup, which is why the Quick start did not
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
| Local | `tasks.db` in the project root | Created on first run |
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
   the same guarantee A1 made with a counter, now enforced by the database.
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

![The tasks table open in a SQLite viewer, showing three rows with id, title, done, created_at and updated_at columns](sqlite-viewer.jpg)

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

**[→ The full exploration](sql-exploration.md)** runs all five of the
assignment's queries and shows what the API returned after each one. It is
generated, not hand-written: `python scripts/sql_exploration.py` executes every
statement for real and records the output.

---

## The bug the second backend found

This is the part worth reporting. `test_a_delete_survives_a_restart` passed against
SQLite for weeks. Against Postgres it failed immediately:

```
AssertionError: assert 3 == 2
  where 3 = len([... {'id': 4, 'title': 'Buy milk'}])
```

`Buy milk` belongs to a *different test*. The persistence tests built their own
clients and relied on the database being empty, which on SQLite is true by
construction — every test gets a brand new file — and on Postgres is not, because
it is one shared server where the previous test's rows are still sitting there.

The test was never really isolated; SQLite was hiding it. That is the argument for
running against the database you actually deploy on, in miniature: the second
implementation did not just prove the interface held, it found a latent defect in
the tests that the first implementation could not.

Fixed with a `fresh_db` fixture that resets between tests, so the persistence tests
now mean the same thing on both backends.

---

## The mortality experiment

The same experiment, run in both assignments. Create a few tasks, delete one, stop
the server, start it again, then `GET /tasks`.

| | A1 — Python list | A2 — SQLite |
|---|---|---|
| Tasks I created | **gone** | still there |
| The task I deleted | **back from the dead** | still gone |
| Ids | restarted at 4 | carry on where they left off |
| What `GET /tasks` returned | the three seed tasks | exactly what I left |

**Why it happened in A1:** the list lived in the Python process's memory.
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
