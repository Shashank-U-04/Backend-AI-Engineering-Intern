"""The storage backends.

One module per database. Each one exports a class satisfying
`app.repository.TaskRepository`, and `app.store` picks between them from a
single environment variable.

Nothing outside this package imports `sqlite3` or `psycopg`.
"""
