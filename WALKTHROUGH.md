# Walkthrough — how this API works, line by line

Read this once and you can explain any part of the codebase in an interview.
Roughly 20 minutes. Order matters: each section builds on the one before.

---

## 0. The one-sentence summary

A request arrives → **FastAPI** matches it to a function by path and method →
**Pydantic** checks the incoming JSON → the function runs a **SQL statement**
against `tasks.db` → FastAPI serialises the result back to JSON with a status code.

Everything below is detail on those five steps.

> **What changed in Week 3.** Step four used to read "the function reads or changes
> a Python list". That is the only sentence in this document that had to change, and
> it is the only thing that changed about the application: not the URLs, not the
> request bodies, not the responses, not the status codes.

---

## 1. `app/models.py` — the shape of the data

Pydantic models do **two jobs from one definition**: they validate incoming JSON
at runtime, and they describe it in the OpenAPI spec that Swagger UI renders.
Write the type once, get validation and documentation for free.

### `Task` — what goes out

```python
class Task(BaseModel):
    id: int
    title: str
    done: bool
```

This is the response shape. `response_model=Task` on a route means FastAPI will
filter the output to exactly these fields — if the store ever returned an object
with a secret extra field, it would not leak.

### `TaskCreate` — what may come in on POST

```python
class TaskCreate(BaseModel):
    title: str = Field(..., max_length=200)
```

**Notice what is missing: `id` and `done`.** That is the whole point. A client
POSTing `{"title": "x", "id": 999, "done": true}` gets a task with the next real
id and `done: false`, because Pydantic simply discards fields the model does not
declare. The rule "the server owns identity and state" is enforced by the type,
not by an `if` statement someone might forget.

`Field(...)` — the literal ellipsis — means **required**. `Field(None)` would mean
optional.

### `_clean_title` — one validator, shared

```python
def _clean_title(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("title must not be empty")
    return cleaned
```

A title of `"   "` is not a title. This trims whitespace and rejects what is left
if it is empty. Both `TaskCreate` and `TaskUpdate` attach it via
`field_validator("title")(_clean_title)`, so the rule exists in exactly one place.

Raising `ValueError` inside a validator is how you tell Pydantic "this input is
invalid" — it catches it and turns it into a validation error, which our error
handler then turns into a `400`.

### `TaskUpdate` — what may come in on PUT

Both fields optional, so you can flip `done` without resending the title. But
sending `{}` would then mean "change nothing", which is a pointless request. The
model validator catches it:

```python
@model_validator(mode="after")
def _require_at_least_one_field(self) -> Self:
    if self.title is None and self.done is None:
        raise ValueError("provide at least one of 'title' or 'done'")
    return self
```

`mode="after"` runs once the individual fields have already been parsed, so you
can compare them against each other.

---

## 2. `app/db.py` — where the data actually lives

The only file in the project that imports `sqlite3`. It owns three things: where
the file is, how to open it, and what the table looks like.

### SQLite is not a server

This is the thing to internalise before anything else. MySQL and PostgreSQL are
programs you install, start, and connect to over a network socket, with users and
passwords and ports. SQLite is a **library**. It opens a file and reads bytes out
of it. "Connecting to the database" means `open()`.

That is why `requirements.txt` did not grow a line this week: `sqlite3` is part of
Python's standard library.

### `connect()` — one connection per operation

```python
@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(database_path())
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()
```

Three things are happening, and the middle one catches people out:

| Line | What it does |
|---|---|
| `row_factory = sqlite3.Row` | Rows arrive indexable by **name**. Without it you get plain tuples, `row[1]` means "title", and reordering a column silently breaks the code. |
| `with connection:` | This is a **transaction**, not a close. It COMMITs if the block ends cleanly and ROLLBACKs if an exception escapes. |
| `finally: close()` | *This* is the close. Forgetting it leaks file handles. |

Why open a new connection every time instead of keeping one? FastAPI runs these
endpoints in a thread pool, and a SQLite connection may not be shared across
threads. A pool of exactly one is the simplest thing that is actually correct.

### `init_db()` — idempotent by construction

```python
connection.executescript(SCHEMA)   # CREATE TABLE IF NOT EXISTS ...
seed_if_empty(connection)          # INSERT only when COUNT(*) is 0
```

Both halves are safe to run repeatedly, which is what lets it run on **every**
startup. `IF NOT EXISTS` makes the first no-op after the first boot; the `COUNT(*)`
check makes the second one. Take either away and restarting the server would either
crash or stack up three more example tasks each time.

It is called from FastAPI's **lifespan**, not at import time — so importing the app
(as the test suite does constantly) never has the side effect of writing a file.

### The schema decisions

See the [database notes](docs/database.md#the-schema) for the annotated `CREATE TABLE`. The
one-line version: `AUTOINCREMENT` so ids are never reused, `done` as `INTEGER`
because SQLite has no boolean, `CHECK (done IN (0,1))` so the database defends that
itself, and timestamps defaulted from the database's clock rather than Python's.

---

## 2b. `app/store.py` — every SQL statement in the project

Same class name, same method names, same return types as Week 2. `main.py` calls
`store.get(task_id)` exactly as it did before and cannot tell the difference.

### `_to_task` — the translation layer

```python
def _to_task(row: sqlite3.Row) -> Task:
    return Task(id=row["id"], title=row["title"], done=bool(row["done"]))
```

`bool(row["done"])` is the entire reason this function exists. The column holds `0`
or `1`; the JSON contract says `true` or `false`. Doing the conversion in one place
means nothing else in the codebase has to know SQLite's type system.

### Ids: `AUTOINCREMENT` replaced `_next_id`

Three ways to pick the next id, two of them broken:

| Approach | Bug |
|---|---|
| `len(tasks) + 1` | Delete task 2 from `[1,2,3]` → len is 2 → next id is **3**, which already exists. Two tasks with id 3. |
| `max(ids) + 1` | Delete the *newest* task (id 4) → max is 3 → next id is **4** again. A new task inherits the deleted one's identity; anything that cached id 4 now shows the wrong row. |
| **A counter that only ever increments** | Correct — and what Week 2 did by hand. |

`AUTOINCREMENT` is that third option, implemented by the database. Better than the
hand-rolled version in one specific way: it stays correct when two inserts happen at
the same moment, which a Python counter incremented across two threads does not.
The test that guards it — `test_ids_do_not_get_reused_after_a_delete` — is unchanged
from Week 2 and still passes.

### `replace` — partial updates in one statement

```sql
UPDATE tasks
   SET title      = COALESCE(?, title),
       done       = COALESCE(?, done),
       updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
 WHERE id = ?
```

`COALESCE(a, b)` returns `a` unless it is NULL, in which case `b`. So passing NULL
for `title` means "keep the title you already have" — and "rename this task" and
"mark it done" become the same query with different parameters.

The alternative is building the `SET` clause from whichever keys the client sent,
which means assembling SQL out of strings. That is the road to injection bugs, and
`COALESCE` avoids needing to walk down it.

### `query` — order of operations, now enforced by SQL

```sql
SELECT * FROM tasks WHERE ... ORDER BY ... LIMIT ? OFFSET ?
```

Filtering still has to happen **before** paging — reverse them and
`?done=false&limit=1` would mean "take the first task, then discard it if it is
done", which can return an empty list even when unfinished tasks exist. In Week 2
that ordering was four sequential Python operations I had to get right. In SQL it is
the language's own evaluation order: `WHERE` is always applied before `LIMIT`.

Two details in that statement:

- **`LIMIT -1`** is SQLite's "no limit". It is needed because SQLite will not accept
  `OFFSET` without a `LIMIT`, so "skip 2, take everything" still has to say something.
- **`ESCAPE`** on the `LIKE`. `%` and `_` are wildcards, so searching for `100%`
  would otherwise match every task. The store escapes them before they reach SQL.

### The one place client input touches the SQL text

Values are bound as `?` parameters, which the database keeps separate from the
query. `ORDER BY` cannot work that way — a sort column is part of the query's
*structure*, not a value — so it is handled by lookup instead:

```python
SORT_ORDERS = {"id": "id", "title": "title COLLATE NOCASE, id", ...}
order = SORT_ORDERS.get(sort, SORT_ORDERS[DEFAULT_SORT])
```

The client's string is a **dict key**, never a fragment of SQL. `?sort=title;DROP
TABLE tasks` finds no key and falls back to `id` — and never gets that far anyway,
because `main.py` types the parameter as a `Literal` and FastAPI rejects it with 400.

### The singleton at the bottom

```python
store = TaskStore()
```

Still here, but it means something different now. In Week 2 this object *was* the
data, so the test suite had to call `store.reset()` between tests or state would
leak. Now it holds nothing at all — it is a stateless gateway to a file — and the
tests isolate themselves by pointing `TASKS_DB_PATH` at a fresh temporary file
instead.

---

## 3. `app/errors.py` — one error shape, everywhere

FastAPI's defaults are close to what the assignment wants, but not identical:

| | FastAPI default | This API |
|---|---|---|
| Error body | `{"detail": "..."}` | `{"error": "..."}` |
| Invalid body | `422 Unprocessable Entity` | `400 Bad Request` |

Rather than fixing that in every route, two exception handlers fix it centrally.

### Why `StarletteHTTPException`, not FastAPI's `HTTPException`

FastAPI's `HTTPException` is a **subclass** of Starlette's. The router raises the
*parent* class for things no route handler is involved in — an unknown URL (404),
a wrong method (405). Registering the handler against the parent catches both
those and everything the routes raise. Register it against FastAPI's subclass
instead — the obvious choice — and a typo'd URL quietly returns
`{"detail": "Not Found"}`, breaking the promise that every error looks the same.
There is a test for this too.

### Turning Pydantic's error list into a sentence

`RequestValidationError.errors()` returns a list of dicts like:

```python
{"loc": ("body", "title"), "msg": "Field required"}
```

`_first_validation_message` takes the first one, drops the `"body"` prefix from
`loc`, and formats `Field 'title': Field required`. Only the first error is shown
— enough to fix the request without dumping Pydantic's internals at the client.

---

## 4. `app/main.py` — the endpoints

### The decorator

```python
@app.post("/tasks", response_model=Task, status_code=201)
def create_task(payload: TaskCreate) -> Task:
```

Reading that line as a sentence: *when a POST arrives at `/tasks`, parse the body
as a `TaskCreate`, run this function, serialise the result as a `Task`, and send
it back with 201.*

FastAPI decides where each parameter comes from **by its type**:

| Parameter | Where it comes from | Why |
|---|---|---|
| `task_id: int` | The path | The name matches `{task_id}` in the route |
| `payload: TaskCreate` | The request body | It is a Pydantic model |
| `done: bool \| None = None` | The query string | Simple type, not in the path |

That is the single most useful thing to understand about FastAPI.

### The shape every write endpoint shares

```python
task = store.get(task_id)
if task is None:
    raise task_not_found(task_id)
# ... only now do the work
```

Look up, bail out early if missing, then act. No nesting, and the 404 is
impossible to forget.

### Why `delete_task` returns a `Response` object

204 means "success, and there is deliberately no body". Returning a normal value
would make FastAPI serialise it into a body, contradicting the status code. An
explicit bare `Response` guarantees the body stays empty.

### `Annotated[...]` on query parameters

```python
limit: Annotated[int | None, Query(ge=1, le=100)] = None
```

`Annotated` attaches metadata to a type without changing it. `ge=1, le=100` are
enforced by Pydantic before the function runs — so `?limit=0` never reaches your
code, and the client gets a 400. Capping at 100 means a client cannot opt out of
pagination.

---

## 5. The request lifecycle, end to end

`POST /tasks` with `{"title": "  Buy milk  "}`:

1. **Uvicorn** accepts the TCP connection and parses the HTTP request.
2. **Starlette's router** matches method `POST` + path `/tasks` → `create_task`.
3. **FastAPI** sees `payload: TaskCreate`, reads the body, parses the JSON.
4. **Pydantic** validates: `title` present ✓, a string ✓, ≤200 chars ✓, then
   `_clean_title` trims it to `"Buy milk"`.
   *(If any check failed → `RequestValidationError` → handler → `400`, and the
   function never runs.)*
5. `create_task` calls `store.add("Buy milk")`, which opens `tasks.db`, runs
   `INSERT INTO tasks (title, done) VALUES (?, 0)`, commits, reads the new row back
   and returns `Task(id=4, done=False)`.
6. **FastAPI** filters through `response_model=Task` and serialises to JSON.
7. **Uvicorn** writes `HTTP/1.1 201 Created` plus the body.

Step 5 is the only one that changed in Week 3, and by the time the response is
written the task is on disk — which is why killing the server at step 7 loses
nothing.

Steps 3, 4 and 6 are the ones you would have had to hand-write without a
framework. That is what "a framework is a box of pre-solved problems" means.

---

## 6. Where Swagger UI comes from

Nobody wrote an `openapi.json` in this repo. FastAPI builds it by reflecting over
the routes — reading type hints, `response_model`s, docstrings, `summary=`,
`tags=` and the Pydantic schemas — and serves it at `/openapi.json`. `/docs` is a
static Swagger UI page pointed at that URL.

The consequence worth internalising: **the docs cannot drift from the code,
because they are generated from it.** Add an endpoint and it appears in `/docs`
with no extra work. Change a field's type and the docs change with it.

---

## 7. Questions to check yourself

1. Why does `TaskCreate` not have an `id` field?
2. What breaks if ids come from `max(ids) + 1` instead of `AUTOINCREMENT`?
3. Why is the exception handler registered against Starlette's `HTTPException`?
4. Why must filtering happen before paging in `query`?
5. Why does each test get its own database file instead of sharing one?
6. Why does `DELETE` return a bare `Response` instead of a dict?
7. Where does `/docs` get its content from?

And the Week 3 half:

8. Why is `init_db()` called from the lifespan rather than at import time?
9. What does `with connection:` do, and what does it *not* do?
10. Why can a sort column not be passed as a `?` parameter, and what is done instead?
11. Why is `done` an `INTEGER` and not a `BOOLEAN`?
12. Why does `reset()` have to delete from `sqlite_sequence` as well as `tasks`?
13. A colleague suggests returning `created_at` in the API response. What does that
    cost, and who pays it?

If you can answer all thirteen, you own this codebase.
