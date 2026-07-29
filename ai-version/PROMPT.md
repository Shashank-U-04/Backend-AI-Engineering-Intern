# The prompt (Stage 7)

> **⚠️ Rewrite this in your own words before submitting.**
>
> Stage 7 says the prompt is *the real exercise* and must be written from memory
> without copying the assignment text. What follows is a **starting point** to
> react to, not something to hand in as-is. Read it, then close it and write your
> own — the differences between your version and this one are the actual lesson.
>
> A good way to do it: cover this file, write your prompt from memory, then
> compare. Whatever you forgot is exactly what the AI will silently decide for you.

---

## Attempt 1 — the prompt as first written

```text
Build a to-do list REST API in Python using FastAPI.

Store tasks in an in-memory list — no database, no files. Seed it with three
example tasks. A task has an integer id, a string title, and a boolean done.

Endpoints:
- GET /tasks — list all tasks
- GET /tasks/{id} — one task
- POST /tasks — create a task from {"title": "..."}, returns 201
- PUT /tasks/{id} — update title and/or done
- DELETE /tasks/{id} — delete, returns 204

Unknown id returns 404. Invalid body returns 400. Errors should be JSON.

Swagger UI should work at /docs.

Keep it in one file and easy to read.
```

**Model used:** _(fill in: Claude / ChatGPT / Gemini + version)_
**Date:** _(fill in)_

---

## What attempt 1 left unspecified

Filled in after running the result — see [COMPARISON.md](COMPARISON.md). The
prompt above never said:

- what the error JSON should **look like** (`{"error": ...}` vs `{"detail": ...}`)
- that a **blank or whitespace-only** title is invalid, not just a missing one
- that `PUT` with an **empty body** `{}` is an error rather than a no-op
- whether the client may set `id` or `done` when creating
- how ids are allocated, and what happens to an id after a delete
- that FastAPI's default `422` was not acceptable and had to be `400`

---

## Attempt 2 — the rematch prompt

> Stage 7 asks you to improve the prompt with what you learned, regenerate, and
> note in one sentence what changed. Write attempt 2 here after you have read
> COMPARISON.md.

```text
_(your improved prompt)_
```

**What changed in one sentence:** _(fill in)_
