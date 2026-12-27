Copied without changes from benchmark commit `44a2f00` (2026-12-27 09:27 UTC). The counted run ended at 09:35 UTC. Last verified: 2026-12-27.

---

# Isolation benchmark: design, committed before the first counted run

**Question.** When several workers with different schema changes test at the same time, how often is a test result wrong, with one shared database and with one database per worktree?

**Workload (synthetic, no language model).** Each worker has its own Git worktree, one migration and ten short tests. A test truncates `orders`, inserts five rows, waits 50 ms and checks the rows. Workers take these roles in order:

1. adds a column with a default
2. renames a column
3. adds a table
4. adds a required column without a default
5. **forgot its migration**: its tests must fail
6. adds an index

**Setups.** `shared_parallel`: one database, all at once. `shared_reset_serial`: one database, reset before each worker, one worker at a time. `isolated_parallel`: one database per worktree made by `worktree-db`, all at once.

**Counted.** 2, 4 and 6 workers, 20 rounds each, setups in random order (seed 20261227). Every round starts from the template.

**Measures.** *Wrong result*: a correct worker fails, or the worker without its migration passes. *Wall time*: from the first setup step to the last result, including creating databases. Git worktree creation without the database, and cleaning up, are timed apart.

**Limits, known in advance.** The roles are chosen because they touch the same table, so the shared rate shows what can happen, not how often it happens in a real project. The 50 ms wait favours parallel setups. One machine.

A one-round pilot was run before this commit to test the scripts. It is not counted.
