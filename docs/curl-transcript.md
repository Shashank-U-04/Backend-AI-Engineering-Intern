# curl -i transcript

Every response below was captured live against `uvicorn app.main:app` on
http://localhost:8000 — nothing here is hand-written.

Regenerate it yourself with `bash scripts/curl-transcript.sh`.

### 1. Create a task → 201
```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title":"Buy milk"}'
HTTP/1.1 201 Created
date: Sun, 02 Aug 2026 11:57:57 GMT
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

### 2. List all tasks → 200
```console
$ curl -i -s http://localhost:8000/tasks
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:57:57 GMT
server: uvicorn
content-length: 199
content-type: application/json

[{"id":1,"title":"Read the Week 2 brief","done":true},{"id":2,"title":"Build the CRUD API","done":false},{"id":3,"title":"Publish it to GitHub","done":false},{"id":4,"title":"Buy milk","done":false}]
```

### 3. Get one task → 200
```console
$ curl -i -s http://localhost:8000/tasks/4
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:57:57 GMT
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

### 4. Update the title → 200
```console
$ curl -i -s -X PUT http://localhost:8000/tasks/4 -H 'Content-Type: application/json' -d '{"title":"Buy oat milk"}'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:57:57 GMT
server: uvicorn
content-length: 44
content-type: application/json

{"id":4,"title":"Buy oat milk","done":false}
```

### 5. Mark it done → 200
```console
$ curl -i -s -X PUT http://localhost:8000/tasks/4 -H 'Content-Type: application/json' -d '{"done":true}'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:57:59 GMT
server: uvicorn
content-length: 43
content-type: application/json

{"id":4,"title":"Buy oat milk","done":true}
```

### 6. Delete it → 204 (empty body)
```console
$ curl -i -s -X DELETE http://localhost:8000/tasks/4
HTTP/1.1 204 No Content
date: Sun, 02 Aug 2026 11:57:59 GMT
server: uvicorn


```

### 7. Confirm it is gone → 404
```console
$ curl -i -s http://localhost:8000/tasks/4
HTTP/1.1 404 Not Found
date: Sun, 02 Aug 2026 11:57:59 GMT
server: uvicorn
content-length: 28
content-type: application/json

{"error":"Task 4 not found"}
```

### 8. Unknown id → 404
```console
$ curl -i -s http://localhost:8000/tasks/99
HTTP/1.1 404 Not Found
date: Sun, 02 Aug 2026 11:57:59 GMT
server: uvicorn
content-length: 29
content-type: application/json

{"error":"Task 99 not found"}
```

### 9. Missing title → 400
```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{}'
HTTP/1.1 400 Bad Request
date: Sun, 02 Aug 2026 11:58:00 GMT
server: uvicorn
content-length: 41
content-type: application/json

{"error":"Field 'title': Field required"}
```

### 10. Blank title → 400
```console
$ curl -i -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title":"   "}'
HTTP/1.1 400 Bad Request
date: Sun, 02 Aug 2026 11:58:00 GMT
server: uvicorn
content-length: 63
content-type: application/json

{"error":"Field 'title': Value error, title must not be empty"}
```

### 11. Empty update body → 400
```console
$ curl -i -s -X PUT http://localhost:8000/tasks/1 -H 'Content-Type: application/json' -d '{}'
HTTP/1.1 400 Bad Request
date: Sun, 02 Aug 2026 11:58:00 GMT
server: uvicorn
content-length: 80
content-type: application/json

{"error":"Field 'body': Value error, provide at least one of 'title' or 'done'"}
```

### 12. Filter by done → 200
```console
$ curl -i -s 'http://localhost:8000/tasks?done=true'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:00 GMT
server: uvicorn
content-length: 54
content-type: application/json

[{"id":1,"title":"Read the Week 2 brief","done":true}]
```

### 13. Search by title → 200
```console
$ curl -i -s 'http://localhost:8000/tasks?search=github'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:01 GMT
server: uvicorn
content-length: 54
content-type: application/json

[{"id":3,"title":"Publish it to GitHub","done":false}]
```

### 14. Paginate → 200
```console
$ curl -i -s 'http://localhost:8000/tasks?limit=2&offset=1'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:01 GMT
server: uvicorn
content-length: 105
content-type: application/json

[{"id":2,"title":"Build the CRUD API","done":false},{"id":3,"title":"Publish it to GitHub","done":false}]
```

### 15. Sort alphabetically → 200
```console
$ curl -i -s 'http://localhost:8000/tasks?sort=title'
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:01 GMT
server: uvicorn
content-length: 158
content-type: application/json

[{"id":2,"title":"Build the CRUD API","done":false},{"id":3,"title":"Publish it to GitHub","done":false},{"id":1,"title":"Read the Week 2 brief","done":true}]
```

### 16. Stats → 200
```console
$ curl -i -s http://localhost:8000/stats
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:02 GMT
server: uvicorn
content-length: 29
content-type: application/json

{"total":3,"done":1,"open":2}
```

### 17. Health check → 200
```console
$ curl -i -s http://localhost:8000/health
HTTP/1.1 200 OK
date: Sun, 02 Aug 2026 11:58:02 GMT
server: uvicorn
content-length: 15
content-type: application/json

{"status":"ok"}
```

