# Isolation benchmark

Last verified: 2026-12-27. Every number here is recomputed from [results.csv](results.csv) by [isolation_summary.py](../../scripts/isolation_summary.py), and a test compares them with this page.

**Result.** When 2, 4 or 6 workers with different schema changes shared one database, test results were wrong in 212 of 240 worker runs, and in every round. With one database per worktree, made by [worktree-db](https://github.com/AnthonyL1996/worktree-db), none of 240 were wrong.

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

## What it shows

- **Sharing broke the tests, not the code.** 212 of the 220 workers that should have passed failed. An agent that sees such a failure may "fix" correct code.
- **Isolation removed every wrong result here.** Zero in 60 rounds is not proof of zero. Workers in a round are not independent, so count rounds: the true share of bad rounds could be up to 4.9% (one-sided 95% limit).
- **Isolation was faster than taking turns, until you count cleaning up.** At 6 workers: 3.74 against 5.75 seconds, but 5.52 with cleaning. Cleaning ran one worktree at a time, took 1.79 seconds at the median and includes removing the worktree. The serial setup had no cleaning counted.
- Sharing was fastest, and useless.

## What it does not show

- **How often this happens in real projects.** The workload is synthetic, and the roles were chosen to touch the same table. It shows what can go wrong.
- **Anything about coding agents.** No agent or language model was involved.
- **False passes.** We expected that a worker without its migration (role 5) might pass thanks to another worker's change. It never did, in any setup.
- **Speed elsewhere.** One Linux machine with 2 cores and a local Postgres 16. Each test waits 50 ms, which favours running in parallel.

## Repeat it

The [design](DESIGN.md) was committed before the counted run of 180 rounds. That order rests on our own commit log. The run used `worktree-db` commit `6e7b2a1`.

```bash
# PGHOST, PGPORT and PGUSER set; app_template made from bench/template.sql; pip install psycopg
WORKTREE_DB_BIN=/path/to/worktree-db python3 evidence/isolation/bench/run.py 20 new.csv
python3 scripts/isolation_summary.py new.csv
```

Two things differ from the counted run: `run.py` now takes `worktree-db` from outside, and `template.sql`, the statement used for the counted run, was added to the repository afterwards.
