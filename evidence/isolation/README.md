# Isolation demonstration

Last verified: 2026-12-27. Every number here is recomputed from [results.csv](results.csv) by [isolation_summary.py](../../scripts/isolation_summary.py), and a test compares them with this page.

**A demonstration on a workload built to collide, not a measurement.** One worker renames a column that the others write to, so sharing a database had to go wrong. What the runs showed:

- A shared database gave at least one wrong test result in every round.
- One database per worktree, made by [worktree-db](https://github.com/AnthonyL1996/worktree-db), gave 0 wrong results in 240 worker runs.

<!-- generated: python3 scripts/isolation_summary.py -->
| Setup | Wrong results | Rounds with a wrong result |
|---|---|---|
| `shared_parallel` | 212 of 240 | 60 of 60 |
| `shared_reset_serial` | 0 of 240 | 0 of 60 |
| `isolated_parallel` | 0 of 240 | 0 of 60 |

| Median seconds per round | 2 workers | 4 workers | 6 workers |
|---|---|---|---|
| `shared_parallel` | 0.87 | 1.02 | 1.28 |
| `shared_reset_serial` | 2.16 | 4.08 | 5.75 |
| `isolated_parallel` | 1.44 | 2.59 | 3.74 |
| `isolated_parallel`, with cleaning up | 1.89 | 3.75 | 5.52 |

## What you may conclude

- A shared database can make correct code fail its tests. An agent that sees that may "fix" code that was right.
- One database per worktree prevented this here. Zero in 60 rounds is not proof of zero: the true share of bad rounds could be up to 4.9% (one-sided 95% limit).

**Not:** how often this happens in real projects, that isolation is faster, or anything about coding agents. No agent took part.

## Deviations and faults

Added 2026-12-27, after an independent review. [DESIGN.md](DESIGN.md) is the prior record and stays as it was.

- **The outcome was built in.** The count of wrong results reflects the chosen roles, not a rate.
- **Creating worktrees was not timed.** The design says it is timed apart. `run.py` does it before the clock starts and records nothing.
- **The shared setups used no worktrees**, only one database. So the setups differ in more than the database.
- **The seconds are not a fair comparison.** `isolated_parallel` leaves out cleaning up, while `shared_reset_serial` includes its resets. The last row adds cleaning, which ran one worktree at a time.
- **No false pass occurred: 0 of 20 in each setup.** The design expected that the worker without its migration (role 5) might pass thanks to another worker. In the shared setup it did fail each time, but in 19 of 20 rounds because of another worker's change. Only once was its own missing column the reported error.
- **Baselines are missing.** One schema per worker, or tests that roll back their transaction, might also prevent the collisions.
- One Linux machine with 2 cores and a local Postgres 16. Each test waits 50 ms, which favours running in parallel.

## Repeat it

The [design](DESIGN.md) was committed before the counted run of 180 rounds. That order rests on our own commit log. The run used `worktree-db` commit `6e7b2a1`, not a release.

```bash
# PGHOST, PGPORT and PGUSER set; app_template made from bench/template.sql; pip install psycopg
WORKTREE_DB_BIN=/path/to/worktree-db python3 evidence/isolation/bench/run.py 20 new.csv
python3 scripts/isolation_summary.py new.csv
```

Two things differ from the counted run: `run.py` now takes `worktree-db` from outside, and `template.sql`, the statement used for the counted run, was added to the repository afterwards.
