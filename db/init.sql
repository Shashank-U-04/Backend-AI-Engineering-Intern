-- The Postgres schema. One file, run from two places.
--
--   1. Postgres itself, the first time the container starts against an
--      empty volume. docker-compose mounts this directory into
--      /docker-entrypoint-initdb.d, which the official image executes on
--      first boot and never again.
--   2. The application at startup, so that pointing it at a database that
--      already exists - or one created before this file did - still ends
--      up with the right table.
--
-- Being run twice is therefore normal, which is why every statement here
-- is written to be safe to repeat.

CREATE TABLE IF NOT EXISTS tasks (
    -- GENERATED ALWAYS refuses an explicitly supplied id, so "the server
    -- owns identity" stops being a convention the application maintains
    -- and becomes a rule the database enforces. It also never reuses a
    -- value, so deleting the newest task cannot free its id for the next
    -- one to inherit.
    id         INTEGER     GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    title      TEXT        NOT NULL,

    -- A real boolean, unlike SQLite's 0/1 integer. The API has always
    -- returned true/false; this is the first backend where that is also
    -- what is stored.
    done       BOOLEAN     NOT NULL DEFAULT FALSE,

    -- TIMESTAMPTZ, not TIMESTAMP: it stores an actual instant rather than
    -- a wall-clock reading with no timezone, so a container in UTC and a
    -- laptop in IST agree on when a row was written.
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Sorting by title is a supported query (`GET /tasks?sort=title`), and it
-- sorts case-insensitively, so the index has to be built on the same
-- expression the query uses - LOWER(title) - or Postgres cannot use it.
CREATE INDEX IF NOT EXISTS tasks_title_lower_idx ON tasks (LOWER(title));

-- Filtering by state is the other supported query (`GET /tasks?done=true`).
CREATE INDEX IF NOT EXISTS tasks_done_idx ON tasks (done);
