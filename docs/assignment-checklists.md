# Assignment checklists

[← back to the README](../README.md)

Every requirement from each brief, with the evidence for it. A1–A4 are one service
growing in the same repo; A5 is a separate program in [`scraper/`](../scraper/).

---

## A5 — The polite scraper

| Requirement | Status |
|---|---|
| Target classified before collecting; robots result recorded | ✅ [`scraper/README.md`](../scraper/README.md) — robots.txt returns 404, recorded as a missing file |
| One command processes 3 catalogue pages, discovers 60 unique URLs | ✅ `python src/main.py` → `catalogue_pages=3, discovered=60, unique_urls=60` |
| Eight raw fields per detail page, plus numeric `price_gbp` | ✅ nine keys per record, `price_gbp` 12.84–57.31 |
| Records schema-validated before storage; failures to `errors.json` | ✅ [`scraper/src/schema.py`](../scraper/src/schema.py), failures carry their reason |
| `books.json` holds exactly 60 unique records, after a rerun too | ✅ 60 records, 60 unique URLs; a rerun is byte-identical by sha256 |
| Identifying user-agent, timeout, ≥500 ms delay, status check, cache | ✅ constants in [`scraper/src/config.py`](../scraper/src/config.py) |
| One broken URL logged and skipped; the run survives | ✅ `--break-one-url` → `failed_pages: 1`, the 60 good records survive |
| `run-report.json` with counts, failures, cache hits, duration | ✅ [pasted in the README](../scraper/README.md#one-real-run) |
| Public repo, 7+ meaningful commits, 5-minute README | ✅ one commit per stage |
| *Stretch:* five parser unit tests | ✅ 19 tests against saved fixtures, run in CI, no network |

---

## A4 — Auth: login & protect

| Requirement | Status |
|---|---|
| Server starts with one documented command | ✅ `pip install -r requirements.txt && uvicorn app.main:app --reload` |
| `.env` used for Supabase keys, `.gitignore` prevents pushing it | ✅ `git add .env` is refused; [`.env.example`](../.env.example) is committed |
| `POST /auth/signup` and `POST /auth/login` talk to Supabase Auth | ✅ [`app/auth/supabase_provider.py`](../app/auth/supabase_provider.py) |
| `GET /protected/profile` extracts and verifies the bearer token | ✅ [`app/auth/guard.py`](../app/auth/guard.py), verified with `auth.get_user(jwt)` |
| Status codes: 201 signup · 200 login/read · 204 logout · 400 missing input · 401 bad token | ✅ [table](../README.md#status-codes), all in the [transcript](auth-curl-transcript.md) |
| Auth check extracted into reusable middleware/dependency | ✅ one `CurrentUser`, used by three routes |
| Second protected route proving the guard is reusable | ✅ `GET /protected/dashboard`, which contains no security code at all |
| Swagger UI at `/docs` with working Bearer authorization | ✅ [screenshot](auth.md#swagger-ui-with-the-padlock), and asserted in the spec by tests |
| Public repo, ≥6 clean commits, comprehensive README | ✅ one commit per stage |
| *Bonus:* AI rematch | ➖ not attempted for this assignment |

---

## A3 — Containerize your stack

| Requirement | Status |
|---|---|
| Postgres runs in Docker with a volume | ✅ [`docker-compose.yml`](../docker-compose.yml), named volume `postgres-data` |
| Whole stack starts with `docker compose up` | ✅ app + db, with a healthcheck so the app waits |
| Connection string from `.env`, gitignored | ✅ `git add .env` is refused; [`.env.example`](../.env.example) is committed |
| Table created with one SQL file | ✅ [`db/init.sql`](../db/init.sql), run by Postgres on first boot *and* by the app at startup |
| Postgres repository replacing the previous one | ✅ [`app/storage/postgres.py`](../app/storage/postgres.py) behind [`app/repository.py`](../app/repository.py) |
| Service and routes unchanged — stated honestly | ✅ [what changed and what did not](database.md#what-changed-and-what-did-not), including the caveats |
| Persistence proven across app + container restart | ✅ [transcript](database.md#proving-persistence), plus a CI job that does it on every push |
| *Stretch:* an index, with `EXPLAIN ANALYZE` before/after | ✅ two indexes in `init.sql`; [measured](database.md#does-the-index-actually-help) |
| *Stretch:* Redis in the compose file, pinged from the app | ✅ [`app/cache.py`](../app/cache.py), [and left idle on purpose](database.md#redis-present-but-deliberately-idle) |

---

## A2 — Connecting your CRUD to the database

| Requirement | Status |
|---|---|
| Same CRUD endpoints as A1 | ✅ untouched — the A1 test suite passes unedited |
| Tasks stored in SQLite, not memory | ✅ `tasks.db`, all SQL in `app/store.py` |
| Data survives server restarts | ✅ [the mortality experiment](database.md#the-mortality-experiment) + `tests/test_persistence.py` |
| Database created automatically if missing | ✅ on startup, via `app/db.py` |
| `tasks` table created automatically if missing | ✅ `CREATE TABLE IF NOT EXISTS` |
| Three example tasks inserted only on first run | ✅ seed-only-when-empty, tested across five restarts |
| CRUD operations use SQL queries | ✅ `SELECT` / `INSERT` / `UPDATE` / `DELETE` |
| Unknown ids return 404, invalid requests 400 | ✅ unchanged from A1 |
| Public repo, README, database screenshot | ✅ [exploring it with SQL](database.md#exploring-it-with-sql) |
| *Extra:* search with `LIKE` | ✅ `/tasks?search=milk`, wildcards escaped |
| *Extra:* filter with `WHERE` | ✅ `/tasks?done=true` |
| *Extra:* sort alphabetically | ✅ `/tasks?sort=title`, `COLLATE NOCASE` |
| *Extra:* statistics with `COUNT()` | ✅ `/stats` counts in SQL, not Python |
| *Extra:* `created_at` / `updated_at` | ✅ stored and maintained; deliberately not exposed |

---

## A1 — Build your first CRUD API

| Requirement | Status |
|---|---|
| Server starts with one documented command | ✅ `pip install -r requirements.txt && uvicorn app.main:app --reload` |
| Full CRUD | ✅ 5 task endpoints |
| Correct status codes with JSON errors | ✅ 200 / 201 / 204 / 400 / 404, all `{"error": ...}` |
| `POST` and `PUT` validate input | ✅ missing, blank, wrong-type and over-long titles → 400 |
| Swagger UI at `/docs`, Try it out works | ✅ [screenshots](../README.md#swagger-ui) |
| Public repo, ≥6 commits, README with endpoint table, curl output, screenshot | ✅ one commit per stage |
| *Stretch:* pagination + why | ✅ [why real APIs never return everything](design-notes.md#why-real-apis-never-return-everything) |
| *Stretch:* AI rematch | ⏳ scaffolded, reflection pending |
