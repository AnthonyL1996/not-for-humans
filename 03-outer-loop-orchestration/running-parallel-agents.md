# Running several agents in parallel

Last verified: 2026-12-27

Parallel workers only pay off when each lane is isolated end-to-end—code, ports, browser displays, and database state—and fails closed if any part of that isolation is missing.

## 1. Per-worktree resource allocation

Assign every worker an integer slot `N` (e.g., `1..4`) derived deterministically from its worktree or orchestrator slot:

| Resource | Per-worker isolation |
|---|---|
| **Code & build cache** | Own `git worktree` on XFS (`reflink=1`); never share a build directory |
| **Ports** | Deterministic offset per slot: app `3000+N`, API `8000+N`, debugger `9200+N` (or pass `PORT=0` and read the bound port) |
| **Browser / UI display** | Own headless browser profile (`--user-data-dir=/tmp/wt-$N`) and ephemeral `Xvnc` display `:$((10+N))` |
| **Database** | Own Postgres database ([local hook](../templates/postgres-worktree-hook.sh)) or Neon branch ([Neon hook](../templates/neon-branch-hook.sh)) |

## 2. Fail-closed startup guard

Never let a worker silently fall back to a shared or production database. Check before launching the agent or test runner:

```bash
test -s .env.localdb || test -s .env.neon || { echo "Missing isolated DB env"; exit 1; }
```

Both hook templates now exit non-zero if required env vars are unset or if a stale database/branch already exists at that worktree path, and both append their `.env.*` file to `.git/info/exclude`.

## 3. Plan limits (Neon vs. local Postgres)

- **Neon schema-only cap:** [Neon's schema-only branches](https://neon.com/docs/guides/branching-schema-only) count against the plan's **root-branch allowance**: **3 on Free, 5 on Launch, 25 on Scale** (including `main`). That leaves at most **2 workers on Free** or **4 on Launch** before creates fail.
- **Local Postgres:** No branch cap; create a dedicated non-superuser `agent` role with `CREATEDB` owning `app_template`. Remember that role can still connect to other databases it owns—use separate roles or containers if you need hard inter-worker DB isolation.

## 4. Cleanup, merge order, and tracking

- **Cleanup on removal:** Always run [cleanup-worktree-db.sh](../templates/cleanup-worktree-db.sh) when removing a worktree (`./templates/cleanup-worktree-db.sh <path> postgres|neon && git worktree remove <path>`). Otherwise recreated worktrees hit stale DBs or exhaust Neon quotas.
- **Merge order & conflicts:** Land schema migrations and shared-interface PRs first, rebase remaining worktrees onto `main`, and re-run each worker's verify command before merging. If two lanes touch the same files, stop parallelizing and serialize them.
- **Measure the setup:** Track **accepted changes, wall time, token cost, and rework rate per worker**. Compare `N` workers against 1 worker given the same total token budget; scale down if accepted changes per dollar drop.
