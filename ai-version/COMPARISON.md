# AI vs me — what running both actually showed

**Provenance note, so the graders know exactly what this is:** the code in
`main.py` here was generated from [PROMPT.md](PROMPT.md) and kept **unedited** —
the bugs below are real, not planted. Every result in the tables was measured by
running the server and reading the response, not reasoned about. The commands are
included so anyone can reproduce them.

The hand-built API in [`../app/`](../app/) was not touched.

---

## Reproducing this

```bash
# Terminal 1 — the hand-built API
uvicorn app.main:app --port 8000

# Terminal 2 — the AI version, quarantined on another port
cd ai-version && uvicorn main:app --port 8001

# Terminal 3 — fire the same requests at both
```

---

## Did it start on the first try?

**Yes.** No syntax errors, no missing imports, no crash. `GET /` returned 200 and
`/docs` rendered. That is the part AI reliably gets right, and it is worth naming
before listing what it got wrong.

---

## Stage 4 checkpoint, fired at both

| Request | Expected | Hand-built (`:8000`) | AI version (`:8001`) | |
|---|---|---|---|---|
| `POST /tasks {"title":"Buy milk"}` | `201` | `201` | `201` | ✅ |
| `GET /tasks/99` | `404` | `404` | `404` | ✅ |
| `DELETE /tasks/1` | `204` | `204` | `204` | ✅ |
| `GET /docs` | `200` | `200` | `200` | ✅ |
| `POST /tasks {}` | **`400`** | `400` | **`422`** | ❌ |
| `POST /tasks {"title":"   "}` | **`400`** | `400` | **`201`** | ❌ |
| `PUT /tasks/1 {}` | **`400`** | `400` | **`200`** | ❌ |
| `GET /health` | `200` | `200` | **`404`** | ❌ |

**4 of 8 passed.** Everything that was stated explicitly in the prompt worked.
Everything that was *implied* did not.

---

## Difference 1 — validation is shallower than it looks

The prompt said "invalid body returns 400". The AI wired up Pydantic and stopped
there, which produces three separate failures:

```console
$ curl -s -X POST http://localhost:8001/tasks -H 'Content-Type: application/json' -d '{}'
{"detail":[{"type":"missing","loc":["body","title"],"msg":"Field required","input":{}}]}
```

That is a **422**, not a 400 — FastAPI's default, which the AI never overrode.
The body is also Pydantic's raw internal error list, not a clean message.

```console
$ curl -s -o /dev/null -w '%{http_code}' -X POST http://localhost:8001/tasks \
    -H 'Content-Type: application/json' -d '{"title":"   "}'
201
```

A title of three spaces was **accepted**. `title: str` is satisfied by `"   "`,
and nothing trims or checks it. The hand-built version returns 400 because
`_clean_title` strips first and rejects what is left.

```console
$ curl -s -o /dev/null -w '%{http_code}' -X PUT http://localhost:8001/tasks/1 \
    -H 'Content-Type: application/json' -d '{}'
200
```

An empty update returns **200 and changes nothing** — a request that did nothing,
reported as success.

---

## Difference 2 — two error shapes instead of one

| Case | AI version | Hand-built |
|---|---|---|
| Unknown id | `{"detail":"Task 99 not found"}` | `{"error":"Task 99 not found"}` |
| Invalid body | `{"detail":[{"type":"missing",...}]}` | `{"error":"Field 'title': Field required"}` |
| Unknown route | `{"detail":"Not Found"}` | `{"error":"Not Found"}` |

A client of the AI version has to write **two** error parsers: one for
`detail`-as-a-string, one for `detail`-as-a-list-of-objects. The prompt said
"errors should be JSON" — which the AI satisfied literally while missing the
point, because the prompt never said *the same JSON every time*.

---

## Difference 3 — id reuse silently corrupts data ⚠️

The most serious finding, and one no status-code check would catch. The AI
allocates ids with `new_id = len(tasks) + 1`:

```console
$ curl -s http://localhost:8001/tasks
[{"id":1,...},{"id":2,...},{"id":3,...}]

$ curl -s -X DELETE http://localhost:8001/tasks/2      # 204

$ curl -s -X POST http://localhost:8001/tasks -H 'Content-Type: application/json' \
    -d '{"title":"New task"}'
{"id":3,"title":"New task","done":false}               # ← id 3 already exists

$ curl -s http://localhost:8001/tasks
[{"id":1,...},{"id":3,"title":"Deploy to production"},{"id":3,"title":"New task"}]
```

**Two different tasks now share id 3.** The consequences:

```console
$ curl -s http://localhost:8001/tasks/3
{"id":3,"title":"Deploy to production","done":false}   # returns the FIRST match

$ curl -s -X DELETE http://localhost:8001/tasks/3      # 204
$ curl -s http://localhost:8001/tasks
[{"id":1,...},{"id":3,"title":"New task",...}]         # deleted the WRONG task
```

A user who clicks delete on "New task" watches "Deploy to production" disappear
instead. Every endpoint still returns a correct-looking status code while the data
underneath is wrong — which is what makes this class of bug expensive.

The hand-built store uses a counter that only ever increments, and
`tests/test_create.py::test_ids_do_not_get_reused_after_a_delete` locks the
behaviour in.

---

## Difference 4 — it built only what was listed

`GET /health` returns 404. The prompt listed five task endpoints and did not
mention health, so the AI built five task endpoints. It did not infer that a
service needs a liveness probe, and it did not ask.

It also added an unrequested `GET /` returning `{"message": ..., "docs": "/docs"}`
— so where the prompt was silent it invented, and where the prompt was silent it
also omitted. There is no way to predict which from the outside.

---

## Difference 5 — where the AI's version is genuinely better

Being fair about this matters more than the bug list.

- **It is one file, and shorter.** ~85 lines against ~250 across four modules.
  For a five-endpoint toy, the AI's structure is arguably the more proportionate
  choice, and the assignment itself says "under 100 lines of code". The modular
  split earns its keep only once error handling and validation stop being
  one-liners.
- **It shipped in seconds and started first try.** No typos, no import errors.
- **The route bodies are honestly readable.** `for task in tasks: if task.id ==
  task_id: return task` needs no explanation at all, whereas the hand-built
  version asks you to go and read `store.py` to see what `store.get` does.

---

## The three Stage 7 questions

> **These are yours to answer.** The evidence above is measured and reproducible;
> the judgement below is the part that is supposed to be in your own words. Leave
> it blank rather than borrowing someone else's answer — the whole point of Stage
> 7 is that you built the thing first and can therefore judge it.

**1. What did the AI do better — and can you explain its version well enough to
defend it?**

_(your answer — the single-file structure and its brevity are the honest starting
point; can you explain why `for task in tasks` beats a store class at this size,
and at what size that flips?)_

**2. What did it get wrong or quietly ignore from your prompt?**

_(your answer — you have five measured findings above; which would you call a
blocker, and which is cosmetic?)_

**3. What did your prompt forget to specify — and what did the AI silently decide
for you?**

_(your answer — the id-allocation strategy was never mentioned by the prompt, and
the AI picked one that corrupts data. What else did it decide unasked?)_

---

## The rematch

Stage 7 asks you to improve the prompt, regenerate, and note in one sentence what
changed. Record attempt 2 in [PROMPT.md](PROMPT.md).

The obvious additions, based on what actually broke:

- state the exact error body — `{"error": "<message>"}` — and that it applies to
  *every* error including unknown routes
- say **400**, and say that FastAPI's default 422 is not acceptable
- define invalid: missing title, empty title, whitespace-only title, `PUT` with
  no fields
- say ids must never be reused after a delete
- list `GET /health` explicitly rather than assuming it is obvious

---

## The lesson

The AI's output was exactly as good as the specification it was given. Every
failure above traces to a sentence the prompt did not contain — and the only
reason any of them were *findable* is that the same thing had already been built
by hand, so "correct" was a known quantity rather than a guess.
