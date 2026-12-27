# Running several agents in parallel

Last verified: 2026-12-27

Parallel workers pay off only when the work splits cleanly and each lane is isolated: code, ports, browser and database. Decide that first with the [escalation ladder](coordination-tax-ladder.md).

| Rule | Basis | Does not apply when |
|---|---|---|
| One worktree and branch per worker | [Git worktrees](https://git-scm.com/docs/git-worktree) keep files and `HEAD` apart, but share branches and, by default, config | Read-only workers |
| One database per worker, checked before start | Own benchmark, synthetic: 212 of 240 test results were wrong with a shared database, 0 of 240 with one each ([data and limits](../evidence/isolation/README.md)) | The task never touches a database |
| If isolation is missing, do not start | Practitioner advice | Never: always check |
| Stop parallel work when lanes touch the same files | Practitioner opinion ([Cognition](https://cognition.com/blog/dont-build-multi-agents)) | The overlap is generated, such as a lockfile you rebuild after merging |

## 1. Give each worker a slot

Slot `N` is 1, 2, 3 and so on.

| Resource | Per worker |
|---|---|
| Code and build output | Own worktree. Never share a build directory |
| Ports | App `3000+N`, API `8000+N`, debugger `9200+N`, or `PORT=0` and read the port back |
| Browser | Own profile, `--user-data-dir=/tmp/wt-$N`, and display `:$((10+N))` if it needs one |
| Database | Own Postgres database or Neon branch, made by `worktree-db` |

Two repositories on one machine need different port ranges.

## 2. Database per worktree

```bash
worktree-db install           # once per repository: post-checkout hook
git worktree add ../wt-1 -b agent/worker-1
worktree-db check ../wt-1     # startup guard: do not start the worker if this fails
worktree-db list              # shows ok, missing and, where detectable, orphan databases
worktree-db clean ../wt-1 && git worktree remove ../wt-1
```

- Postgres is the default and needs `PGUSER`. For Neon, add `--backend neon` to `install` and set `NEON_PROJECT_ID`.
- Clean before you remove the worktree, or the database stays behind. `list` finds those. `clean` exits 3 if there was nothing to delete.
- Unset an inherited `DATABASE_URL` in the worker. It may point at a shared database.
- One Postgres role can open every database it owns. This stops accidents, not a hostile worker. Use separate roles or containers for that.
- Neon [schema-only branches](https://neon.com/docs/guides/branching-schema-only) count as root branches, `main` included: 3 per project on Free, 5 on Launch, 25 on Scale. That leaves room for 2, 4 or 24 workers at most.

## 3. Start and stop

[workers.sh](../examples/parallel/workers.sh) does the steps above for N workers ([how to use it](../examples/parallel/README.md)). It starts nobody unless every check passes, and `stop --clean` never deletes commits that `HEAD` holds and no branch does.

## 4. When a worker dies

Do not restart it blindly. Look first:

1. **Processes.** Is anything still running, such as a dev server or test database? Stop it.
2. **Log.** Out of memory, quota, crash or a bad command? The same cause will strike again.
3. **Git.** Run `git status`, `git stash list` and `git log <base>..HEAD` in its worktree. On a detached `HEAD`, or in the middle of a rebase, save the commits first: `git branch rescue HEAD`. `git worktree remove` does not warn about them. If no Git process is running, remove a leftover `index.lock`.
4. **Database.** Run `worktree-db check <path>`. It shows that the database is there, not that a migration finished. Compare the migration table with the files.

| Finding | Action |
|---|---|
| Useful work, database sound | **Resume:** commit it as work in progress, then start a fresh session with the brief, `git log` and the failing verify output |
| Useful work, database in doubt | Commit. Then `worktree-db clean <path>`, `worktree-db create <path>`, migrate again and resume |
| Nothing worth keeping | **Discard:** remove database, worktree and branch, then start again |
| Same crash twice | Stop. Shrink the task or fix the machine |

A dead worker's claims are not evidence. Run the verify command yourself before you use its work.

## 5. Merge order

1. Merge schema migrations and shared interfaces first, one at a time.
2. Rebase the other worktrees on `main` and run each verify command again. Two green branches can still break together.
3. Two lanes changed the same file? Finish one, then the other.

## 6. Measure

Track accepted changes, cost, wall time, rework and human review time. Compare N workers with one worker on the same total budget. Go back to fewer workers if accepted changes per unit of cost drop.
