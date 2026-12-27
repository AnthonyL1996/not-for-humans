# workers.sh

Last verified: 2026-12-27

Starts N agents, each in its own worktree, branch and database, and stops them again. An example to copy and adapt, not a product.

```bash
worktree-db install                               # once per repository
workers.sh start 3 -- ./run-agent.sh              # slots 1, 2 and 3
workers.sh status
workers.sh stop                                   # stop, keep all work
workers.sh start --resume 3 -- ./run-agent.sh     # continue in the same worktrees
workers.sh stop --clean                           # also remove databases and worktrees
```

It needs Git, Bash, `ps` and [worktree-db](https://github.com/AnthonyL1996/worktree-db) on your `PATH`.

`run-agent.sh` is yours. It runs inside the worktree and gets `WORKER_SLOT`, `PORT`, `API_PORT` and `DEBUG_PORT`. For example, it can read the brief `tasks/$WORKER_SLOT.md` and call your agent. `DATABASE_URL` and `PGDATABASE` are unset, so load the worktree's env file yourself.

## What it guarantees

- It starts no worker unless `worktree-db check` passes for **every** slot.
- If preparation fails, it removes the worktrees and branches of that run. It drops only databases that passed their check, because another one may be older than this run.
- If a worker fails in the first seconds, it stops the others and keeps all worktrees.
- `stop --clean` checks that a worktree can go before it drops the database. It keeps both if there are uncommitted files (also those hidden by `skip-worktree` or `assume-unchanged`), commits on no branch or tag, an unfinished rebase, merge, cherry-pick, revert or bisect, a lock, or submodules.
- `--discard-uncommitted` deletes uncommitted files only, never the commits above. A branch is deleted only if it never moved from its start and another branch or tag holds that commit.
- A database that was already cleaned is no error. `--resume` makes a new one, without the worker's changes, and says so.
- It does not kill a process whose start time differs from the one it recorded.

## What it does not do

- It does not sandbox the agent. See [security](../../01-substrate-os/security.md).
- It does not check that ports are free, limit tokens, or restart workers.
- `stop --clean` deletes files that Git ignores, as `git worktree remove` does. That includes a Git repository inside an ignored folder.
- It looks at the current `HEAD` only. Commits that the agent itself left behind, by a reset or by switching away from a detached `HEAD`, are lost with the worktree's reflog.
- If a worker ends but its child processes live on, it reports them and leaves the kill to you.

States: `running`, `exited:<code>`, `exited:stopped`, `died` (no exit code), `orphaned` (only children left), `prepared`. In `status`, `on=detached` means that new commits are on no branch yet. For a dead worker, see [when a worker dies](../../03-outer-loop-orchestration/running-parallel-agents.md#4-when-a-worker-dies). Logs and state are in `.git/parallel-workers/`.

Tests use a stub agent and a stub `worktree-db` on Linux. `tests/test_integration.py` uses the real `worktree-db` and Postgres 16. It passed on 2026-12-27 with commit `af9ae11`, and CI runs it with that commit. The script has not been tried on macOS, with a real Neon project, or with a real agent.
