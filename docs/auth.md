# Authentication (Supabase)

[← back to the README](../README.md)

Before A4 the API was wide open. Six endpoints later, three of them need a token —
and this service still never sees a password, never stores a hash and never signs a
token itself.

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

**[→ Full 15-request transcript](auth-curl-transcript.md)** — signup, duplicate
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

---

## Setting up Supabase (5 minutes)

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

`.env` is **gitignored**; [`.env.example`](../.env.example) is committed with the
same keys and placeholder values.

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

---

## How the guard works

A protected route declares its protection in its signature, and that is the entire
security code in the file:

```python
@router.get("/dashboard")
def dashboard(user: CurrentUser) -> dict[str, object]:
    ...           # by the time this line runs, the token is verified
```

`CurrentUser` resolves [`app/auth/guard.py`](../app/auth/guard.py), which parses the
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

---

## Decisions worth defending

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

---

## What is *not* protected

`/tasks` and friends are still open to the world. That is deliberate: the assignment
specifies which doors are locked, and quietly locking the rest would have broken
every existing test, transcript and screenshot in this repo for a requirement nobody
made.

It is also the honest state of things — this is an API where anyone can still delete
anyone's task. The next step, and the reason `AuthUser.id` exists, is
**authorization**: rows owned by a user id, and a `WHERE user_id = ...` on every
query. Authentication answers *who are you*; that question only becomes useful once
something is allowed to depend on the answer.

---

## Swagger UI, with the padlock

![Swagger UI showing padlock icons beside /auth/logout, /protected/profile and /protected/dashboard, and no padlock beside /auth/signup, /auth/login, /public/info or the task endpoints](swagger-auth.jpg)

Click **Authorize 🔓**, paste the `access_token` from `/auth/login` (alone — Swagger
adds the word `Bearer`), and the padlocked endpoints work from *Try it out*:

![Swagger Try it out on GET /protected/profile returning 200 with the caller's id, email and created_at](swagger-authorized.jpg)

That is a live response from a real Supabase project — `id`, `email` and
`created_at`, and nothing else. **The token in the curl box is redacted**, because a
JWT is a credential and this repository is public; the session it came from was
signed out immediately after the screenshot, and the request right after that
returned 401.

The padlock appears because the route is protected, not because a decorator was
remembered: FastAPI derives the security scheme from the same `HTTPBearer`
dependency the guard uses, so the documentation cannot claim a lock the code does
not have. [`tests/test_openapi_security.py`](../tests/test_openapi_security.py)
asserts it in both directions — every protected operation requires the scheme, and
**no open one does**. A spec that locks everything is as wrong as one that locks
nothing, and it is the failure nobody notices, because over-documenting a lock
breaks no request.

---

## Testing auth without Supabase

The auth tests never reach the network, and that is structural rather than a
promise: `tests/conftest.py` blanks `SUPABASE_URL` and `SUPABASE_KEY` before the app
is imported, so there is no credential in the environment for a test to accidentally
use. A suite that could create real accounts on a real project would do exactly that,
every time anyone ran `pytest`.

Two seams do the work, and they test different things:

- **Route tests** swap in [`tests/fakes.py`](../tests/fakes.py) — an identity provider
  in a dictionary — via `dependency_overrides`. The routes are not mocked or
  patched; they ask for an `IdentityProvider` as they always do and get a different
  one, so every status code, header and body on the way out is the real thing.
- **Provider tests** hand `SupabaseIdentityProvider` a four-method stub. What is
  being checked there is *translation*: whether Supabase issues valid JWTs is
  Supabase's problem, whether this codebase turns their exception into the right
  status code is mine. It is also how the awkward paths get covered — a timeout, a
  signup that returns no user, a `None` where the SDK's type says `Optional`.
