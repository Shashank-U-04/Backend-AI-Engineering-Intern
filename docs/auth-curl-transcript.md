# curl -i transcript: auth

> **Not yet captured.** This file is generated, not hand-written — it is produced by
> firing real requests at a running server connected to a real Supabase project:
>
> ```bash
> uvicorn app.main:app &            # with SUPABASE_URL and SUPABASE_KEY set
> bash scripts/auth-transcript.sh
> ```
>
> It is committed in this state deliberately rather than filled in with plausible
> output. Every other transcript in this repo is real, and a hand-written one that
> looked identical would quietly make all of them worth less.

The fifteen requests it captures, in order:

| # | Request | Expected |
|---|---|---|
| 1 | `GET /public/info` with no credentials | `200` |
| 2 | `GET /protected/profile` with no token | `401` |
| 3 | `POST /auth/signup` | `201` |
| 4 | The same signup again | `400` |
| 5 | Signup with no password | `400` |
| 6 | `POST /auth/login`, wrong password | `401` |
| 7 | Login as an account that does not exist | `401`, byte-identical to #6 |
| 8 | `POST /auth/login`, correct | `200` + both tokens |
| 9 | `GET /protected/profile` with the token | `200` |
| 10 | `GET /protected/dashboard`, same token | `200` |
| 11 | The token with one character changed | `401` |
| 12 | The right token under the wrong scheme | `401` |
| 13 | `POST /auth/logout` | `204`, empty body |
| 14 | The same token immediately afterwards | `401` |
| 15 | `GET /public/info` again | `200` |

The script redacts anything shaped like a JWT before writing this file. A token is a
credential and this repository is public.
