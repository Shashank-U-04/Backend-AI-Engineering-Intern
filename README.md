# Task API — a CRUD to-do API in FastAPI

[![CI](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml/badge.svg)](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small REST API that manages a to-do list — create, read, update and delete tasks —
with interactive Swagger documentation at `/docs`.

Built for **FlyRank Internship · Backend AI Engineering · Week 2 · Assignment BE-01**.

Tasks live in an in-memory Python list. There is **no database**, by design —
see [The mortality experiment](#the-mortality-experiment) below.

---

## Contents

- [Quick start](#quick-start) · [Endpoints](#endpoints) · [Status codes](#status-codes)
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

Filters apply **before** paging, so `?done=false&limit=1` means "the first unfinished
task", not "the first task, if it happens to be unfinished".

### The task object

```json
{ "id": 1, "title": "Read the Week 2 brief", "done": true }
```

`id` and `done` are owned by the server. A client that POSTs its own `id` is
politely ignored — new tasks always start at the next id with `done: false`.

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

**[→ Full 16-request transcript](docs/curl-transcript.md)** covering the whole CRUD
cycle, every error case, and the extras. Regenerate it any time with
`bash scripts/curl-transcript.sh`.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

44 tests, 99% coverage. The suite enforces a floor of 80% and fails below it.

```
44 passed
TOTAL  153 stmts   1 miss   99%
```

Tests are grouped by the stage that introduced them: `test_meta.py`,
`test_read.py`, `test_create.py`, `test_update_delete.py`, `test_extras.py`.

CI runs the suite on Python 3.11, 3.12 and 3.13, plus a smoke job that starts the
real server and asserts every status code in the CRUD cycle.

---

## How it is built

```
app/
  main.py     the five task endpoints + /stats, /reset, and the OpenAPI metadata
  models.py   Pydantic models — one definition doing validation AND documentation
  store.py    the in-memory list, behind a small class
  errors.py   one JSON error shape for the whole API
tests/        44 tests, one file per stage
docs/         Swagger screenshots + the full curl transcript
ai-version/   Stage 7 only — AI-generated code, quarantined from the real app
scripts/      regenerate the curl transcript
```

Three decisions worth explaining:

1. **A separate `TaskCreate` model from `Task`.** The client never gets to choose
   `id` or `done`. Splitting the input model from the output model makes that a
   rule the framework enforces, not a check I have to remember to write.

2. **Ids come from a counter, not `len()` or `max()`.** With `len()`, deleting task
   2 from `[1,2,3]` would make the next id `3` — colliding with a task that still
   exists. With `max()+1`, deleting the *newest* task frees its id for reuse, so a
   new task silently inherits a deleted one's identity. A monotonic counter avoids
   both. There is a test for this.

3. **Errors are handled centrally.** Registering against Starlette's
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

> **Note on hosting this particular app:** because state lives in process memory,
> two instances would each hold a different list, and a restart wipes everything.
> That is fine for a demo and unacceptable for production — which is exactly the
> problem next week's database assignment solves.

---

## The mortality experiment

Create a few tasks, stop the server, start it again, then `GET /tasks`.

**What happened:** the tasks I created were gone, and the list was back to the
three seed tasks — while a task I had *deleted* was alive again.

**Why:** the list lives in the Python process's memory. Stopping the process frees
that memory, and starting a new one re-runs `store.py` from scratch, which rebuilds
the list from `SEED_TASKS`. Nothing was ever written anywhere that outlives the
process. A database is a program whose entire job is to hold data somewhere that
survives a restart — which is why Week 3 exists.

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

| Requirement | Status |
|---|---|
| Server starts with one documented command | ✅ `pip install -r requirements.txt && uvicorn app.main:app --reload` |
| Full CRUD on an in-memory list, no database | ✅ 5 task endpoints, list in `app/store.py` |
| Correct status codes with JSON errors | ✅ 200 / 201 / 204 / 400 / 404, all `{"error": ...}` |
| `POST` and `PUT` validate input | ✅ missing, blank, wrong-type and over-long titles → 400 |
| Swagger UI at `/docs`, Try it out works | ✅ [screenshots above](#swagger-ui) |
| Public repo, ≥6 commits, README with endpoint table, curl output, screenshot | ✅ one commit per stage |
| *Stretch:* pagination + why | ✅ [above](#why-real-apis-never-return-everything) |
| *Stretch:* Stage 7 AI rematch | ⏳ scaffolded, reflection pending |

---

## Licence

[MIT](LICENSE) © Shashank U
