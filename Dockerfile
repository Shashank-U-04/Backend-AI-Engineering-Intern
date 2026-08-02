# Small, reproducible image for any container host (Render, Railway, Fly, Cloud Run).
FROM python:3.13-slim

# Fail fast and log immediately rather than buffering output.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Dependencies first: this layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# The schema file. The database container runs it on first boot via a
# compose mount, but the app applies it at startup too, so the image needs
# its own copy.
COPY db ./db

# Run as a non-root user - containers should never default to root.
RUN useradd --create-home --uid 1000 appuser

# The database goes on a volume, not into the image.
#
# Two reasons. A container's writable layer dies with the container, so a
# tasks.db written into /app would vanish on every redeploy - the exact
# problem this week was about. And appuser cannot write to /app anyway,
# because root owns it, so the app would fail on its first INSERT.
ENV TASKS_DB_PATH=/data/tasks.db
RUN mkdir -p /data && chown appuser:appuser /data
VOLUME ["/data"]

USER appuser

# Hosting platforms inject the port to bind. 8000 is the local default.
ENV PORT=8000
EXPOSE 8000

# Shell form so $PORT is expanded at runtime, not baked in at build time.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
