# Walkthrough — how this API works, line by line

Read this once and you can explain any part of the codebase in an interview.
Roughly 20 minutes. Order matters: each section builds on the one before.

---

## 0. The one-sentence summary

A request arrives → **FastAPI** matches it to a function by path and method →
**Pydantic** checks the incoming JSON → the function reads or changes a **Python
list** → FastAPI serialises the result back to JSON with a status code.

Everything below is detail on those five steps.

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

## 2. `app/store.py` — the "database"

A class wrapping a Python list. No database this week, on purpose.

### Why a class and not a bare list?

Because a bare module-level list is mutable by anyone who imports it. Wrapping it
means every read hands back a **copy** (`return list(self._tasks)`), so a caller
who mutates the result cannot corrupt the store.

### `_next_id` — the subtlest code in the repo

Three ways to pick the next id, two of them broken:

| Approach | Bug |
|---|---|
| `len(tasks) + 1` | Delete task 2 from `[1,2,3]` → len is 2 → next id is **3**, which already exists. Two tasks with id 3. |
| `max(ids) + 1` | Delete the *newest* task (id 4) → max is 3 → next id is **4** again. A new task inherits the deleted one's identity; anything that cached id 4 now shows the wrong row. |
| **A counter that only ever increments** | Correct. Ids are never reused. |

So the store keeps `self._next_id`, hands it out, and increments. There is a test
for this in `tests/test_create.py::test_ids_do_not_get_reused_after_a_delete`.

### `replace` — updating without mutating

```python
updated = task.model_copy(update=changes)
self._tasks[self._index_of(task.id)] = updated
```

`model_copy` builds a **new** Task rather than editing the old one in place, then
the new object replaces the old one in the list. Anything still holding a
reference to the previous version keeps seeing the value it was handed, which
makes bugs far easier to reason about.

`changes` is built by only including fields that were actually supplied — that is
what makes "update just `done`" leave the title alone.

### `query` — order of operations

```python
filter by done → filter by search → offset → limit
```

Filtering must come **before** paging. Reverse them and `?done=false&limit=1`
would mean "take the first task, then discard it if it is done" — which can
return an empty list even when unfinished tasks exist.

### The singleton at the bottom

```python
store = TaskStore()
```

Python caches imported modules, so every `from app.store import store` across the
whole process gets the *same* object. That is why all requests see the same list —
and why the test suite has to call `store.reset()` between tests, or a task
created in one test would leak into the next.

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
5. `create_task` calls `store.add("Buy milk")` → new `Task(id=4, done=False)`.
6. **FastAPI** filters through `response_model=Task` and serialises to JSON.
7. **Uvicorn** writes `HTTP/1.1 201 Created` plus the body.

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
2. What breaks if `_next_id` uses `max(ids) + 1` instead of a counter?
3. Why is the exception handler registered against Starlette's `HTTPException`?
4. Why must filtering happen before paging in `query`?
5. Why does the test suite call `store.reset()` before every test?
6. Why does `DELETE` return a bare `Response` instead of a dict?
7. Where does `/docs` get its content from?

If you can answer all seven, you own this codebase.
