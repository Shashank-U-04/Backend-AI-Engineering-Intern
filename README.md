# Backend AI Engineering — FlyRank Internship

[![CI](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml/badge.svg)](https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Two programs. A **task API** that grew across four assignments — from a Python list
to SQLite to Postgres in Docker to Supabase-authenticated — and a **polite scraper**
that turns messy HTML into schema-checked JSON.

| # | Assignment | What it built | Where |
|---|---|---|---|
| A1 | Build your first CRUD API | The to-do API, tasks in memory | `app/` · `3fd6c4a` → `7e494a9` |
| A2 | Connecting your CRUD to the database | Same API, storage moved to SQLite | `app/` · `a5097c3` → `c8f9e01` |
| A3 | Containerize your stack | Same API, Postgres + Redis in Docker | `app/` · `7db6ea0` → `4467ba2` |
| A4 | Auth — login & protect | Same API, Supabase JWT auth | `app/` · `c4eaee1` → `HEAD` |
| A5 | The polite scraper | A scraping pipeline → checked JSON | **[`scraper/`](scraper/)** |

A1–A4 are commit ranges rather than folders because their briefs call it *"the same
repo growing, not a new project"* — the same five endpoints have now run on a Python
list, a SQLite file and a Postgres server, with `app/main.py`
[unedited since A2](docs/database.md#what-changed-and-what-did-not). A5 is a
genuinely different program, so it gets its own folder, which is what its brief asks
for.

---

## Quick start

**The task API** — you need Python 3.11+:

```bash
pip install -r requirements.txt && uvicorn app.main:app --reload
```

Now at **http://localhost:8000**, docs at **http://localhost:8000/docs**. There is no
database to install or migrate: on first run the app creates `tasks.db` and inserts
three example tasks.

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

**The whole stack** — API + Postgres + Redis, one command:

```bash
cp .env.example .env     # once
docker compose up
```

**The scraper** — see [`scraper/README.md`](scraper/README.md).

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
| `GET` | `/` | — | Describe the API | `200` | — |
| `GET` | `/health` | — | Liveness probe | `200` | — |
| `GET` | `/tasks` | — | List tasks (filter, search, paginate) | `200` | `400` bad query |
| `GET` | `/tasks/{id}` | — | Get one task | `200` | `404` unknown id |
| `POST` | `/tasks` | — | Create a task | `201` | `400` invalid body |
| `PUT` | `/tasks/{id}` | — | Update a task | `200` | `400` invalid body · `404` unknown id |
| `DELETE` | `/tasks/{id}` | — | Delete a task | `204` | `404` unknown id |
| `GET` | `/stats` | — | Count tasks by state | `200` | — |
| `POST` | `/reset` | — | Restore the 3 seed tasks | `200` | — |

The task endpoints predate auth and are deliberately still open — see
[what is *not* protected](docs/auth.md#what-is-not-protected).

**Query parameters on `GET /tasks`:** `done` (boolean), `search` (case-insensitive
title match), `limit` (1–100), `offset` (≥ 0), `sort` (`id` · `title` · `done` ·
`created_at`). Filters apply **before** paging, and all five are a single SQL
statement rather than four passes over a list.

**The task object:**

```json
{ "id": 1, "title": "Read the brief", "done": true }
```

`id` and `done` are owned by the server. The row behind it carries `created_at` and
`updated_at`, which the API deliberately does not return — storing more than you
publish is normal.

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

**Every** error — including unknown routes and wrong HTTP methods — returns the same
`{"error": "..."}` envelope, reshaped centrally in [`app/errors.py`](app/errors.py)
so no route handler has to remember it.

---

## Authentication

This service never sees a password, never stores a hash and never signs a token
itself — that belongs to an identity provider.

```
client  ──(email, password)──▶  Supabase   checks them, issues a signed JWT
client  ──(Bearer <jwt>)─────▶  this API   verifies it with Supabase, opens the door
```

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
     -H 'Content-Type: application/json' \
     -d '{"email":"test@example.com","password":"password123"}' \
     | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl localhost:8000/protected/profile -H "Authorization: Bearer $TOKEN"   # 200
```

A protected route declares its protection in its signature — `user: CurrentUser` —
and contains no security code at all. Verification asks Supabase rather than
checking the signature locally, which is what makes **logout take effect now**: the
transcript shows a token returning `204` on logout and `401` one second later, an
hour before it would have expired.

**[→ Setup, the guard, and seven decisions worth defending](docs/auth.md)** ·
**[→ Full 15-request transcript](docs/auth-curl-transcript.md)**

---

## Swagger UI

Open **http://localhost:8000/docs**. FastAPI generates the spec from the type hints
in the code, so the documentation cannot drift from the implementation — it *is* the
implementation.

![Swagger UI listing every endpoint](docs/swagger-ui.jpg)

Padlocks appear beside exactly the three protected routes, and
[`tests/test_openapi_security.py`](tests/test_openapi_security.py) asserts it in
both directions — every protected operation requires the scheme, and no open one
does.

---

## `curl -i` output

```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title":"Buy milk"}'
HTTP/1.1 201 Created
content-type: application/json

{"id":4,"title":"Buy milk","done":false}

$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{}'
HTTP/1.1 400 Bad Request

{"error":"Field 'title': Field required"}

$ curl -i -s http://localhost:8000/tasks/99
HTTP/1.1 404 Not Found

{"error":"Task 99 not found"}
```

**[→ Full 17-request transcript](docs/curl-transcript.md)** — recaptured against the
SQLite version, and `git diff` on it comes back empty apart from the `date:` headers.
Every status line, header and body is byte-identical to what the in-memory version
produced, which is the strongest evidence here that the database changed nothing a
client can see.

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
pytest                                       # SQLite — no server needed
TEST_DATABASE_URL=postgresql://... pytest    # Postgres
```

If the interface leaks — if any route or response depends on which database is
underneath — one of those two runs goes red. Both run in CI on every push, on Python
3.11, 3.12 and 3.13, plus a smoke job that starts the real server and a job that
proves persistence across a container restart.

---

## Deeper reading

The detail lives in `docs/` so this page stays readable.

| | |
|---|---|
| **[Authentication](docs/auth.md)** | Supabase setup, how the guard works, seven decisions, what is *not* protected |
| **[The database & the stack](docs/database.md)** | Why SQLite, the schema, Docker + Postgres, proving persistence, the idle Redis, whether the index earns its keep |
| **[How it is built](docs/design-notes.md)** | The file layout, the repository interface, six design decisions, deploy, AI vs me |
| **[Assignment checklists](docs/assignment-checklists.md)** | Every requirement from all five briefs, with its evidence |
| **[WALKTHROUGH.md](WALKTHROUGH.md)** | The codebase explained file by file |

---

## Licence

[MIT](LICENSE) © Shashank U
