# Does the index actually help?

Real `EXPLAIN ANALYZE` output from the compose stack, against a `tasks` table
seeded to **200,003 rows**. Nothing here is hand-written.

```sql
INSERT INTO tasks (title, done)
SELECT 'Task ' || md5(random()::text), (random() < 0.5)
  FROM generate_series(1, 200000);
ANALYZE tasks;
```

`ANALYZE` matters: the planner chooses using table statistics, and without
refreshing them after a bulk insert it is choosing based on a table it thinks still
has three rows.

---

## Query A — finding a task by title

This is the shape behind `GET /tasks?search=`, and the reason
`tasks_title_lower_idx` is built on `LOWER(title)`: the search is
case-insensitive, so an index on the raw column could not be used.

### Without the index

```console
                                    QUERY PLAN
------------------------------------------------------------------------------------
 Gather  (cost=1000.00..5137.73 rows=1000 width=59) (actual time=1.198..69.718 rows=1 loops=1)
   Workers Planned: 1
   Workers Launched: 1
   ->  Parallel Seq Scan on tasks  (cost=0.00..4037.73 rows=588 width=59) (actual time=28.460..60.908 rows=0 loops=2)
         Filter: (lower(title) = 'task d2e848439793ff52e2437eda8c1e01c9'::text)
         Rows Removed by Filter: 100001
 Planning Time: 3.098 ms
 Execution Time: 70.035 ms
```

**Sequential scan.** Postgres read every row, applied the filter, and threw away
100,001 of them per worker to find one. It was worth starting a second process just
to share the reading.

### With the index

```console
                                    QUERY PLAN
------------------------------------------------------------------------------------
 Index Scan using tasks_title_lower_idx on tasks  (cost=0.42..8.44 rows=1 width=59) (actual time=0.043..0.045 rows=1 loops=1)
   Index Cond: (lower(title) = 'task d2e848439793ff52e2437eda8c1e01c9'::text)
 Planning Time: 1.383 ms
 Execution Time: 0.118 ms
```

**Index scan**, and no rows discarded at all.

| | Without | With |
|---|---|---|
| Plan | Parallel Seq Scan | Index Scan |
| Rows examined | 200,002 | 1 |
| Execution time | **70.035 ms** | **0.118 ms** |

Roughly **590× faster**, and the gap widens with the table: the sequential scan is
O(n) while the index lookup is O(log n). At three rows — the size this table has in
normal use — the index would have been pure overhead. That is the real lesson:
"add an index" is not a virtue, it is a trade, and the trade only pays at scale.

---

## Query B — filtering by `done`

The more interesting result, because here the index is **not** used.

```console
 Seq Scan on tasks  (cost=0.00..4273.03 rows=100148 width=59) (actual time=0.012..20.770 rows=99732 loops=1)
   Filter: done
   Rows Removed by Filter: 100271
 Planning Time: 1.224 ms
 Execution Time: 24.657 ms
```

`tasks_done_idx` exists and the planner ignored it — correctly. About half the rows
match, so using the index would mean reading most of the index *and then* visiting
most of the table anyway. Reading the table straight through is cheaper.

An index earns its place through **selectivity**. A boolean splitting a table
50/50 has almost none, which makes `tasks_done_idx` close to dead weight: it costs
storage and slows every write, and the planner declines to use it. On a table where
99% of tasks were finished it would be a different story, and a *partial* index
(`WHERE done = false`) would be better still.

### The same query as the API actually issues it

The API never asks for a hundred thousand rows — `limit` is capped at 100:

```console
 Limit  (cost=0.42..1.91 rows=20 width=59) (actual time=0.039..0.050 rows=20 loops=1)
   ->  Index Scan using tasks_pkey on tasks  (cost=0.42..7480.46 rows=100148 width=59) (actual time=0.037..0.046 rows=20 loops=1)
         Filter: done
         Rows Removed by Filter: 21
 Planning Time: 1.415 ms
 Execution Time: 0.115 ms
```

**24.657 ms → 0.115 ms**, and not because of an index I added — the primary key's
index was enough. `ORDER BY id LIMIT 20` lets Postgres walk the pk in order and
stop after 20 matches, discarding only 21 rows on the way.

Which is the argument for pagination restated as a query plan: the `LIMIT` did more
for this query than either index did, because it changed the amount of work from a
function of how much data exists into a function of how much the client asked for.

---

## What I would keep

| Index | Verdict |
|---|---|
| `tasks_title_lower_idx` | **Keep.** 590× on the search path, and unused searches cost only write overhead. |
| `tasks_done_idx` | **Honestly, drop it** on this data. Kept for now because the assignment asked for an index and it is instructive to have one the planner refuses. On skewed data, or as a partial index, it would earn its place. |

Reproduce with `docker compose up -d`, then the SQL at the top of this file.
