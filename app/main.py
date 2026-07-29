"""Stage 1 - The front door.

`GET /` now describes the API instead of just waving, and `GET /health`
gives monitoring tools a one-line "am I alive?" answer. Load balancers,
Kubernetes and uptime checkers all poll an endpoint exactly like this.

Run it:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI()

API_VERSION = "1.0"


@app.get("/")
def root():
    """Describe the API so a newcomer knows what lives here."""
    return {
        "name": "Task API",
        "version": API_VERSION,
        "endpoints": ["/tasks"],
    }


@app.get("/health")
def health():
    """Liveness probe. Returns 200 as long as the process can answer."""
    return {"status": "ok"}
