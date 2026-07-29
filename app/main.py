"""Stage 0 - Hello, server.

The doors open before the restaurant serves food. This is the smallest
FastAPI app that can answer an HTTP request.

Run it:  uvicorn app.main:app --reload
Then:    curl -i http://localhost:8000/
"""

from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def hello():
    return {"message": "Hello from the Task API"}
