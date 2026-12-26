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

See the [escalation ladder](coordination-tax-ladder.md) before picking one.
