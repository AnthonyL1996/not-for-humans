# Software development

- Default: [builder and verifier](../03-outer-loop-orchestration/7-orchestration-patterns.md).
- Parallel lanes only for cleanly separated modules, each with its own worktree and database branch.
- Enforce module boundaries with lint rules.
- Pull requests carry [verification artifacts](../02-inner-loop-verification/verification-artifacts.md).
- Reviewers, one concern each: security and auth, edge cases, query efficiency, simplicity.
- A person decides on merge. Passing tests is not the same as mergeable: in a [METR review](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) of 296 agent PRs that passed the grader, its pass rate was about 24 points above maintainers' merge rate, after adjusting for how often they merged human patches.
