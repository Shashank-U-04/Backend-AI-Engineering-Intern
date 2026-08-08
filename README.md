# Task API — a CRUD to-do API in FastAPI

[![CI](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml/badge.svg)](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small REST API that manages a to-do list — create, read, update and delete tasks —
with interactive Swagger documentation at `/docs`, a storage layer that has now
been swapped twice without the API noticing, and **JWT authentication backed by
Supabase**.

Built for **FlyRank Internship · Backend AI Engineering**.

```bash
docker compose up     # API + Postgres, one command
```

### The assignments in this repo

The task API below is **one service that grew across four assignments** — the
briefs call it *"the same repo growing, not a new project"*, so each assignment
is a range of commits rather than a folder. A5 is a genuinely different program,
so it gets its own folder.

| # | Assignment | What it built | Where |
|---|---|---|---|
| A1 | Build your first CRUD API | The to-do API, tasks in memory | `app/` · `3fd6c4a` → `7e494a9` |
| A2 | Connecting your CRUD to the database | Same API, storage moved to SQLite | `app/` · `a5097c3` → `c8f9e01` |
| A3 | Containerize your stack | Same API, Postgres + Redis in Docker | `app/` · `7db6ea0` → `4467ba2` |
| A4 | Auth — login & protect | Same API, Supabase JWT auth | `app/` · `c4eaee1` → `HEAD` |
| A5 | The polite scraper | A scraping pipeline → checked JSON | **[`scraper/`](scraper/)** |

The same five endpoints have now run on **a Python list, a SQLite file, and a
Postgres server**. Across all three: same URLs, same request bodies, same
responses, same status codes. `app/main.py` has not been edited since the SQLite
assignment — [`git` says so](#what-changed-and-what-did-not), and the same test
suite passes against both remaining backends.

---

## Contents

- [Quick start](#quick-start) · [Endpoints](#endpoints) · [Status codes](#status-codes)
- [**Authentication**](#authentication-supabase) · [Setting up Supabase](#setting-up-supabase-5-minutes) · [How the guard works](#how-the-guard-works)
- [**Running the stack**](#running-the-stack-docker--postgres) · [**What changed and what did not**](#what-changed-and-what-did-not) · [**Proving persistence**](#proving-persistence)
- [Redis](#redis-present-but-deliberately-idle) · [Does the index help?](#does-the-index-actually-help)
- [The database](#the-database) · [Exploring it with SQL](#exploring-it-with-sql)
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

| Method | Path | Auth | Purpose | Success | Errors |
|---|---|---|---|---|---|
| `POST` | `/auth/signup` | — | Create an account | `201` | `400` missing/blank fields, or refused by Supabase |
| `POST` | `/auth/login` | — | Exchange credentials for a JWT | `200` | `400` missing fields · `401` wrong credentials |
| `POST` | `/auth/logout` | **Bearer** | Revoke the token server-side | `204` | `401` missing/invalid token |
| `GET` | `/public/info` | — | Public data | `200` | — |
| `GET` | `/protected/profile` | **Bearer** | The caller's own user record | `200` | `401` missing/invalid token |
| `GET` | `/protected/dashboard` | **Bearer** | A second protected route | `200` | `401` missing/invalid token |

Everything below predates auth and is deliberately still open — see
[what is *not* protected](#what-is-not-protected).

| Method | Path | Auth | Purpose | Success | Errors |
|---|---|---|---|---|---|
| `GET` | `/` | — | Describe the API | `200` | — |
| `GET` | `/health` | — | Liveness probe | `200` | — |
| `GET` | `/tasks` | — | List tasks (filter, search, paginate) | `200` | `400` bad query |
| `GET` | `/tasks/{id}` | — | Get one task | `200` | `404` unknown id |
| `POST` | `/tasks` | — | Create a task | `201` | `400` invalid body |
| `PUT` | `/tasks/{id}` | — | Update a task | `200` | `400` invalid body · `404` unknown id |
| `DELETE` | `/tasks/{id}` | — | Delete a task | `204` | `404` unknown id |
| `GET` | `/stats` | — | Count tasks by state | `200` | — |
| `POST` | `/reset` | — | Restore the 3 seed tasks | `200` | — |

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
| `200 OK` | Successful read, update, or login | The resource |
| `201 Created` | `POST /tasks` or `POST /auth/signup` succeeded | The new task / the new user |
| `204 No Content` | `DELETE` or `POST /auth/logout` succeeded | *(empty by design)* |
| `400 Bad Request` | Missing/blank title or credentials, empty update body, bad query param, signup refused | `{"error": "..."}` |
| `401 Unauthorized` | Wrong credentials, or a token that is missing, malformed, expired, invalid or signed out | `{"error": "..."}` + `WWW-Authenticate: Bearer` |
| `404 Not Found` | No task with that id | `{"error": "Task 99 not found"}` |
| `503 Service Unavailable` | An `/auth` or `/protected` route while Supabase is unconfigured | `{"error": "Authentication is not configured on this server"}` |

The `401`s carry `WWW-Authenticate: Bearer` because RFC 9110 says they must — it is
what tells a client to go and get a token rather than simply retry.

**Every** error in this API — including unknown routes and wrong HTTP methods —
returns the same `{"error": "..."}` envelope. FastAPI's default is `{"detail": ...}`
with `422` for validation failures; both are reshaped centrally in
[`app/errors.py`](app/errors.py) so no route handler has to remember it.

---

## Authentication (Supabase)

Before this assignment the API was wide open. Six endpoints later, three of them
need a token — and this service still never sees a password, never stores a hash
and never signs a token itself.

That work belongs to an **identity provider**, and delegating it is the
recommendation rather than a shortcut. Rolling your own means picking a password
hash, getting its cost factor right, storing a signing secret, and handling
rotation, expiry, refresh and email confirmation. Each of those is a well-known
way to leak every account you have.

```
client  ──(email, password)──▶  Supabase   checks them, issues a signed JWT
client  ──(Bearer <jwt>)─────▶  this API   verifies it with Supabase, opens the door
```

Three curl commands, end to end:

```bash
curl -X POST localhost:8000/auth/signup -H 'Content-Type: application/json' \
     -d '{"email":"test@example.com","password":"password123"}'          # 201

TOKEN=$(curl -s -X POST localhost:8000/auth/login \
     -H 'Content-Type: application/json' \
     -d '{"email":"test@example.com","password":"password123"}' \
     | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl localhost:8000/protected/profile -H "Authorization: Bearer $TOKEN"   # 200
```

**[→ Full 15-request transcript](docs/auth-curl-transcript.md)** — signup, duplicate
signup, wrong password, the tampered token, logout, and the same token failing
immediately afterwards. Captured live against a real Supabase project, JWTs
redacted; regenerate it with `bash scripts/auth-transcript.sh`.

The two requests worth reading are 13 and 14, one second apart:

```console
$ curl -i -s -X POST localhost:8000/auth/logout -H 'Authorization: Bearer <token>'
HTTP/1.1 204 No Content

$ curl -i -s localhost:8000/protected/profile -H 'Authorization: Bearer <token>'
HTTP/1.1 401 Unauthorized
{"error":"Invalid or expired token"}
```

Same token, still nowhere near its one-hour expiry. That 401 is the difference
between a logout the server honours and one that only asks the client to forget.

### Setting up Supabase (5 minutes)

1. Create a free project at [supabase.com](https://supabase.com).
2. **Project Settings → API**: copy the **Project URL** and the **anon / public**
   key. Not the `service_role` key — that one bypasses every rule Supabase has and
   belongs nowhere near an application.
3. **Authentication → Sign In / Providers → Email**: turn **Confirm email off** for
   local testing. Leave it on and signup returns a user with no session, so login
   answers 401 until the emailed link is clicked. The API reports this rather than
   leaving you guessing — `POST /auth/signup` returns
   `"email_confirmation_required": true`.
4. Put both values in `.env`:

```bash
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_KEY=your-anon-public-key
```

`.env` is **gitignored**; [`.env.example`](.env.example) is committed with the same
keys and placeholder values.

Start the server and it says which of those two states it is in — both lines below
are real output:

```console
INFO:  Server running and connected to Supabase at https://xxxxxxxx.supabase.co (GoTrue v2.195.0)
INFO:  Server running and not connected to Supabase: auth is switched off (set SUPABASE_URL and SUPABASE_KEY)
```

`create_client()` performs no I/O, so "the client was built" would prove nothing.
That first line is earned by calling GoTrue's own `/health` endpoint and reporting
what came back, which is why the second line exists at all: a startup message
printed unconditionally would be a log that lies on precisely the day you need it
to be honest.

The second line is not a failure. **Auth is optional infrastructure**, the same
convention as `DATABASE_URL` and `REDIS_URL`: unset means "this feature is off",
not "crash on startup". The `/auth` and `/protected` routes answer `503`, and
everything else works exactly as it always did — which is why the test suite and CI
run with no Supabase project at all.

### How the guard works

A protected route declares its protection in its signature, and that is the entire
security code in the file:

```python
@router.get("/dashboard")
def dashboard(user: CurrentUser) -> dict[str, object]:
    ...           # by the time this line runs, the token is verified
```

`CurrentUser` resolves [`app/auth/guard.py`](app/auth/guard.py), which parses the
`Authorization` header and verifies the token with Supabase **before** the handler
runs. `/protected/dashboard` contains no security code whatsoever — it has never
heard of a Bearer header — and is nonetheless impossible to reach without a valid
token.

The assignment says *middleware*; a **dependency** is the better tool here.
Middleware sees every request and has to work out from the path whether this one
needs a token — a rule written in one place about routes defined somewhere else,
which drifts the moment a path is renamed. A dependency travels with the route it
protects, and it can *return* the user instead of leaving the route to fish it back
out of the request.

### Decisions worth defending

1. **Verification asks Supabase, rather than checking the signature locally.**
   Local verification would save a network hop and would keep saying yes to a
   revoked token until it expired on its own. Asking the provider is what makes
   logout take effect *now*. There is a test that signs a session out and watches
   the same token stop working on the next request.

2. **Logout revokes server-side.** A logout that only tells the client to forget
   its copy leaves the token valid for the rest of its life — so anyone who already
   copied it, which is the entire threat model, is still inside.

3. **Wrong password and unknown email return the byte-identical 401.** Distinguishing
   them turns the login endpoint into a way to ask which addresses have accounts here.
   There is a test asserting the two responses are identical.

4. **Missing and invalid are two different 401s.** `Access token required` means no
   credential arrived; `Invalid or expired token` means one did and it was worthless.
   A client debugging an integration needs to tell those apart.

5. **The profile is the token's owner, never a parameter.** No route reads a user id
   from a URL or a body, so there is no version of `/protected/profile` that returns
   someone else's record. An endpoint like `/profile/{user_id}` that verifies the
   token without comparing the two is authenticated and still wide open.

6. **Responses publish three user fields, not Supabase's object.** Supabase returns
   app metadata, provider identities and confirmation timestamps; forwarding all of
   it would mean whatever the provider adds next silently becomes part of this API.

7. **The SDK's `persist_session` and `auto_refresh_token` are turned off.** The
   client is written for a browser, where one client belongs to one person. Here it
   is shared by every request, so a stored session would be one user's credentials
   in a global variable, handed to whoever asked next.

### What is *not* protected

`/tasks` and friends are still open to the world. That is deliberate: the assignment
specifies which doors are locked, and quietly locking the rest would have broken
every existing test, transcript and screenshot in this repo for a requirement nobody
made.

It is also the honest state of things — this is an API where anyone can still delete
anyone's task. The next step, and the reason `AuthUser.id` exists, is
**authorization**: rows owned by a user id, and a `WHERE user_id = ...` on every
query. Authentication answers *who are you*; that question only becomes useful once
something is allowed to depend on the answer.

### Swagger UI, with the padlock

![Swagger UI showing padlock icons beside /auth/logout, /protected/profile and /protected/dashboard, and no padlock beside /auth/signup, /auth/login, /public/info or the task endpoints](docs/swagger-auth.jpg)

Click **Authorize 🔓**, paste the `access_token` from `/auth/login` (alone — Swagger
adds the word `Bearer`), and the padlocked endpoints work from *Try it out*:

![Swagger Try it out on GET /protected/profile returning 200 with the caller's id, email and created_at](docs/swagger-authorized.jpg)

That is a live response from a real Supabase project — `id`, `email` and
`created_at`, and nothing else. **The token in the curl box is redacted**, because a
JWT is a credential and this repository is public; the session it came from was
signed out immediately after the screenshot, and the request right after that
returned 401.

The padlock appears because the route is protected, not because a decorator was
remembered: FastAPI derives the security scheme from the same `HTTPBearer`
dependency the guard uses, so the documentation cannot claim a lock the code does
not have. [`tests/test_openapi_security.py`](tests/test_openapi_security.py) asserts
it in both directions — every protected operation requires the scheme, and **no open
one does**. A spec that locks everything is as wrong as one that locks nothing, and
it is the failure nobody notices, because over-documenting a lock breaks no request.

---

## Running the stack (Docker + Postgres)

```bash
cp .env.example .env     # once
docker compose up
```

That is the whole thing. It starts two containers — the API on
**http://localhost:8000** and Postgres on **5432** — creates the schema, seeds the
three example tasks, and puts the data on a volume that outlives both.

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

Three containers come up: the API, Postgres, and a [Redis](#redis-present-but-deliberately-idle)
that nothing reads from yet.

### Configuration lives in `.env`, not in the code

`.env` is **gitignored**. [`.env.example`](.env.example) is committed with the same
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

So [`app/cache.py`](app/cache.py) is not imported by `main.py`. No route touches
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
asked for — which is [the pagination argument](#why-real-apis-never-return-everything)
restated as a query plan.

**[→ Full EXPLAIN ANALYZE output](docs/explain-analyze.md)**, including which of
the two indexes I would actually keep.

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

166 tests, 96% coverage, enforced by a floor of 80%. None of them need a database
server, a Supabase project, or a network.

**The same suite runs against both backends**, with no test edited between runs:

```bash
pytest                                                   # SQLite — no server needed
TEST_DATABASE_URL=postgresql://... pytest                # Postgres
```

```
166 collected
  SQLite   : 158 passed, 8 skipped   96.28%     (measured locally)
  Postgres : run by CI on every push — the same 166, none of them edited
```

### Testing auth without Supabase

The auth tests never reach the network, and that is structural rather than a
promise: `tests/conftest.py` blanks `SUPABASE_URL` and `SUPABASE_KEY` before the app
is imported, so there is no credential in the environment for a test to accidentally
use. A suite that could create real accounts on a real project would do exactly that,
every time anyone ran `pytest`.

Two seams do the work, and they test different things:

- **Route tests** swap in [`tests/fakes.py`](tests/fakes.py) — an identity provider
  in a dictionary — via `dependency_overrides`. The routes are not mocked or
  patched; they ask for an `IdentityProvider` as they always do and get a different
  one, so every status code, header and body on the way out is the real thing.
- **Provider tests** hand `SupabaseIdentityProvider` a four-method stub. What is
  being checked there is *translation*: whether Supabase issues valid JWTs is
  Supabase's problem, whether this codebase turns their exception into the right
  status code is mine. It is also how the awkward paths get covered — a timeout, a
  signup that returns no user, a `None` where the SDK's type says `Optional`.

The skips are deliberate and go in both directions: a handful of tests assert
things true of one backend specifically — that a file appears on disk, that `done`
is stored as 0 and 1, that `sqlite_sequence` exists, that `id` is
`GENERATED ALWAYS AS IDENTITY`. They are marked and sit out the other backend's run
rather than being watered down into something that passes everywhere.

If the interface leaks — if any route or response depends on which database is
underneath — one of those two runs goes red. Both run in CI on every push.

### The bug the second backend found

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

CI runs the suite on Python 3.11, 3.12 and 3.13, plus a smoke job that starts the
real server and asserts every status code in the CRUD cycle.

---

## How it is built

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
docs/             screenshots, the curl transcripts, the SQL exploration
ai-version/       Assignment A1 only — AI-generated code, quarantined
scripts/          regenerate the curl transcripts and the SQL exploration
```

The auth package repeats the storage layer's shape on purpose: an interface, one
real implementation behind it, and a single line that picks one. That is what lets
the entire route layer be tested with no Supabase project, no credentials and no
network — `tests/fakes.py` is an identity provider that lives in a dictionary, and
FastAPI's `dependency_overrides` swaps it in without the routes being mocked,
patched or modified.

Two files are worth opening if you read nothing else.

**[`app/repository.py`](app/repository.py)** is the contract. Note what is absent
from it: no `connect`, no `commit`, no cursor, no SQL. A caller cannot tell whether
tasks live in a file, a server, or a dictionary — and that ignorance is what makes
the backend swappable. It is a `Protocol` rather than a base class, so the
implementations inherit from nothing and simply have the right methods.

**[`app/store.py`](app/store.py)** is the swap, and it is essentially one line:

```python
store = PostgresTaskStore() if DATABASE_URL else SqliteTaskStore()
```

`main.py` still does `from app.store import store` and calls the same eight
methods. It has no idea which object it got and no way to find out without going
looking — so every route, status code and response body is identical either way,
not because I was careful but because there is no code path by which the difference
could reach them.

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

### A4 — Supabase Auth

| Requirement | Status |
|---|---|
| Server starts with one documented command | ✅ `pip install -r requirements.txt && uvicorn app.main:app --reload` |
| `.env` used for Supabase keys, `.gitignore` prevents pushing it | ✅ `git add .env` is refused; [`.env.example`](.env.example) is committed |
| `POST /auth/signup` and `POST /auth/login` talk to Supabase Auth | ✅ [`app/auth/supabase_provider.py`](app/auth/supabase_provider.py) |
| `GET /protected/profile` extracts and verifies the bearer token | ✅ [`app/auth/guard.py`](app/auth/guard.py), verified with `auth.get_user(jwt)` |
| Status codes: 201 signup · 200 login/read · 204 logout · 400 missing input · 401 bad token | ✅ [table above](#status-codes), all in the [transcript](docs/auth-curl-transcript.md) |
| Auth check extracted into reusable middleware/dependency | ✅ one `CurrentUser`, used by three routes |
| Second protected route proving the guard is reusable | ✅ `GET /protected/dashboard`, which contains no security code at all |
| Swagger UI at `/docs` with working Bearer authorization | ✅ [screenshot](#swagger-ui-with-the-padlock), and asserted in the spec by tests |
| Public repo, ≥6 clean commits, comprehensive README | ✅ one commit per stage |
| *Bonus:* Stage 7 AI rematch | ➖ not attempted for this assignment |

### A3 — Postgres in Docker

| Requirement | Status |
|---|---|
| Postgres runs in Docker with a volume | ✅ [`docker-compose.yml`](docker-compose.yml), named volume `postgres-data` |
| Whole stack starts with `docker compose up` | ✅ app + db, with a healthcheck so the app waits |
| Connection string from `.env`, gitignored | ✅ `git add .env` is refused; [`.env.example`](.env.example) is committed |
| Table created with one SQL file | ✅ [`db/init.sql`](db/init.sql), run by Postgres on first boot *and* by the app at startup |
| Postgres repository replacing the previous one | ✅ [`app/storage/postgres.py`](app/storage/postgres.py) behind [`app/repository.py`](app/repository.py) |
| Service and routes unchanged — stated honestly | ✅ [above](#what-changed-and-what-did-not), including the caveats |
| Persistence proven across app + container restart | ✅ [transcript](#proving-persistence), plus a CI job that does it on every push |
| *Stretch:* an index, with `EXPLAIN ANALYZE` before/after | ✅ two indexes in `init.sql`; [measurement below](#does-the-index-actually-help) |
| *Stretch:* Redis in the compose file, pinged from the app | ✅ [`app/cache.py`](app/cache.py), [below](#redis-present-but-deliberately-idle) |

### A2 — connecting the CRUD to a database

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

### A1 — the CRUD API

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
