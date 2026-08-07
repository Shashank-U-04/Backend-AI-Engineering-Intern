# curl -i transcript: auth

Captured live against `uvicorn app.main:app` on http://localhost:8000, talking to a real
Supabase project. Nothing here is hand-written.

Regenerate it with `bash scripts/auth-transcript.sh`. Every run signs up a
fresh throwaway address, because Supabase refuses a duplicate.

> **Tokens below are redacted.** A JWT is a credential, and this file is
> committed to a public repository. The tokens were real when captured and
> the sessions have since been signed out.

### 1. Public info, no credentials at all → 200
```console
$ curl -i -s http://localhost:8000/public/info
HTTP/1.1 200 OK
date: Fri, 07 Aug 2026 17:25:30 GMT
server: uvicorn
content-length: 52
content-type: application/json

{"message":"Welcome stranger! This info is public."}
```

### 2. Protected profile with no token → 401
```console
$ curl -i -s http://localhost:8000/protected/profile
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:31 GMT
server: uvicorn
content-length: 33
content-type: application/json
www-authenticate: Bearer

{"error":"Access token required"}
```

### 3. Sign up → 201
```console
$ curl -i -s -X POST http://localhost:8000/auth/signup -H 'Content-Type: application/json' -d '{"email":"demo-1786123529@example.com","password":"password123"}'
HTTP/1.1 201 Created
date: Fri, 07 Aug 2026 17:25:31 GMT
server: uvicorn
content-length: 176
content-type: application/json

{"user":{"id":"e76597ae-7ca5-4c0e-9f7d-4cf9996733e2","email":"demo-1786123529@example.com","created_at":"2026-08-07T17:25:32.206115+00:00"},"email_confirmation_required":false}
```

### 4. Sign up the same address again → 400
```console
$ curl -i -s -X POST http://localhost:8000/auth/signup -H 'Content-Type: application/json' -d '{"email":"demo-1786123529@example.com","password":"password123"}'
HTTP/1.1 400 Bad Request
date: Fri, 07 Aug 2026 17:25:32 GMT
server: uvicorn
content-length: 35
content-type: application/json

{"error":"User already registered"}
```

### 5. Missing password → 400
```console
$ curl -i -s -X POST http://localhost:8000/auth/signup -H 'Content-Type: application/json' -d '{"email":"demo-1786123529@example.com"}'
HTTP/1.1 400 Bad Request
date: Fri, 07 Aug 2026 17:25:33 GMT
server: uvicorn
content-length: 44
content-type: application/json

{"error":"Field 'password': Field required"}
```

### 6. Wrong password → 401
```console
$ curl -i -s -X POST http://localhost:8000/auth/login -H 'Content-Type: application/json' -d '{"email":"demo-1786123529@example.com","password":"wrong-password"}'
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:33 GMT
server: uvicorn
content-length: 37
content-type: application/json
www-authenticate: Bearer

{"error":"Invalid login credentials"}
```

### 7. An account that does not exist → 401, byte-identical to the above
```console
$ curl -i -s -X POST http://localhost:8000/auth/login -H 'Content-Type: application/json' -d '{"email":"nobody-at-all@example.com","password":"wrong-password"}'
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:34 GMT
server: uvicorn
content-length: 37
content-type: application/json
www-authenticate: Bearer

{"error":"Invalid login credentials"}
```

### 8. Log in → 200 with both tokens
```console
$ curl -i -s -X POST http://localhost:8000/auth/login -H 'Content-Type: application/json' -d '{"email":"demo-1786123529@example.com","password":"password123"}'
HTTP/1.1 200 OK
date: Fri, 07 Aug 2026 17:25:35 GMT
server: uvicorn
content-length: 1179
content-type: application/json

{"access_token":"eyJhbGciO...REDACTED...","refresh_token":"...REDACTED...","token_type":"bearer","expires_in":3600,"user":{"id":"e76597ae-7ca5-4c0e-9f7d-4cf9996733e2","email":"demo-1786123529@example.com","created_at":"2026-08-07T17:25:32.206115+00:00"}}
```

### 9. The profile, with the token → 200
```console
$ curl -i -s http://localhost:8000/protected/profile -H 'Authorization: Bearer eyJhbGciO...REDACTED...'
HTTP/1.1 200 OK
date: Fri, 07 Aug 2026 17:25:36 GMT
server: uvicorn
content-length: 131
content-type: application/json

{"id":"e76597ae-7ca5-4c0e-9f7d-4cf9996733e2","email":"demo-1786123529@example.com","created_at":"2026-08-07T17:25:32.206115+00:00"}
```

### 10. The second protected route, same token → 200
```console
$ curl -i -s http://localhost:8000/protected/dashboard -H 'Authorization: Bearer eyJhbGciO...REDACTED...'
HTTP/1.1 200 OK
date: Fri, 07 Aug 2026 17:25:37 GMT
server: uvicorn
content-length: 155
content-type: application/json

{"message":"Welcome back, demo-1786123529@example.com.","user_id":"e76597ae-7ca5-4c0e-9f7d-4cf9996733e2","member_since":"2026-08-07T17:25:32.206115+00:00"}
```

### 11. One character changed → 401
```console
$ curl -i -s http://localhost:8000/protected/profile -H 'Authorization: Bearer eyJhbGciO...REDACTED...'
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:39 GMT
server: uvicorn
content-length: 36
content-type: application/json
www-authenticate: Bearer

{"error":"Invalid or expired token"}
```

### 12. The wrong scheme → 401
```console
$ curl -i -s http://localhost:8000/protected/profile -H 'Authorization: Basic eyJhbGciO...REDACTED...'
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:39 GMT
server: uvicorn
content-length: 33
content-type: application/json
www-authenticate: Bearer

{"error":"Access token required"}
```

### 13. Log out → 204, empty body
```console
$ curl -i -s -X POST http://localhost:8000/auth/logout -H 'Authorization: Bearer eyJhbGciO...REDACTED...'
HTTP/1.1 204 No Content
date: Fri, 07 Aug 2026 17:25:40 GMT
server: uvicorn


```

### 14. The same token, immediately after logging out → 401
```console
$ curl -i -s http://localhost:8000/protected/profile -H 'Authorization: Bearer eyJhbGciO...REDACTED...'
HTTP/1.1 401 Unauthorized
date: Fri, 07 Aug 2026 17:25:41 GMT
server: uvicorn
content-length: 36
content-type: application/json
www-authenticate: Bearer

{"error":"Invalid or expired token"}
```

### 15. ...and the public route never cared → 200
```console
$ curl -i -s http://localhost:8000/public/info
HTTP/1.1 200 OK
date: Fri, 07 Aug 2026 17:25:41 GMT
server: uvicorn
content-length: 52
content-type: application/json

{"message":"Welcome stranger! This info is public."}
```

