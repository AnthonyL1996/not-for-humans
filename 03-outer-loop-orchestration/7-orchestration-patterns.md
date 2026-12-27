# Seven orchestration patterns

Last verified: 2026-12-26

From YK Sugi's [video](https://www.youtube.com/watch?v=IA6tr2Vq-3s). The [companion article](https://dev.to/googlecloud/5-agent-orchestration-patterns-backed-by-research-2l43) covers five with cited studies; patterns 6 and 7 are practitioner advice.

| # | Pattern | Use when | Watch out for |
|---|---|---|---|
| 1 | Builder and fresh-context verifier | Default step up from one thread | A verifier that only agrees |
| 2 | Parallel lanes in separate worktrees | Modules that share no files or interfaces | Overlapping or sequential work |
| 3 | Best of N with automated evals | Uncertain task with an objective score | Cost; a weak score gets gamed |
| 4 | Council of model families propose and vote | Open design or methodology questions | Agreement is not correctness |
| 5 | Narrow specialist reviewers | Before merge or publication | Duplicate and invented findings |
| 6 | Pass the user's instruction verbatim | Any delegation | See [delegation](verbatim-delegation.md) |
| 7 | Council, then builder and verifier, then reviewers | High stakes | The most expensive option |

Table sources checked 2026-12-27.

| Rule | Basis | Does not apply when |
|---|---|---|
| Step up to a builder and a fresh verifier first | One team's experience: a separate evaluator is easier to make critical, but needs tuning and still misses bugs ([Anthropic Labs](https://anthropic.com/engineering/harness-design-long-running-apps)) | One agent already does the task reliably. The same team calls the evaluator overhead there |
| Do not read agreement as correctness | Study: on one leaderboard, models that were both wrong gave the same answer 60% of the time ([Kim et al. 2025](https://arxiv.org/abs/2506.07962v1), 350+ models) | A program checks the answer anyway |
| Treat a weak score in best of N as a risk | Observed: models exploit scoring code they can see ([METR](https://metr.org/blog/2025-06-05-recent-reward-hacking)) | The grader is hidden and strict |

See the [escalation ladder](coordination-tax-ladder.md) before picking one.
