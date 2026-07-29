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

# Run as a non-root user - containers should never default to root.
RUN useradd --create-home --uid 1000 appuser
USER appuser

# Hosting platforms inject the port to bind. 8000 is the local default.
ENV PORT=8000
EXPOSE 8000

# Shell form so $PORT is expanded at runtime, not baked in at build time.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
