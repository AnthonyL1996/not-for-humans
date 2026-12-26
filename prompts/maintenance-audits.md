# Maintenance audit prompts

Condensed rewrites of ten prompts from [Theo's thread](https://x.com/theo/status/2136193752117252340). Read the original for the full wording. Run them with no auto-merge.

1. **Keep history.** Check every agent config on every machine keeps transcripts for at least six months.
2. **Compute bottlenecks.** From agent history, find where CPU, RAM or compute held work up. Open PRs ranked by gain and risk.
3. **Slow tool calls.** Find where time goes waiting on tools and what could be 10x faster. PRs ranked the same way.
4. **10x hunt.** Have a separate agent search for a hidden 10x runtime win. No measurement, no claim; fix in its own worktree with before and after numbers.
5. **History to evals.** Turn recurring failures into an eval, confirm it reproduces them, then improve prompts, skills and tools against it.
6. **Slop audit.** Catalogue junk (tests that cannot fail, no-op wrappers, dead shims), read every file against it, and have a second agent argue each finding is needed. Report only.
7. **Cost and latency.** Find repeated queries, over-fetching, missing caches and noisy jobs. Try to disprove each before building. Leave billing, auth, migrations and deletion alone.
8. **Stale PRs and issues.** Flag fixed, duplicate or out-of-scope items. Get approval before closing any.
9. **Slow and flaky tests.** Measure time and flake rate, keep tests that caught real regressions, propose trimming the rest with numbers.
10. **Faster CI.** Split and parallelise; state time saved, 30-day saving and merge risk per PR.

## Extra checks

- Do new dependencies exist, and are they the intended ones?
- Did an agent change tests, graders or CI config?
- Any secrets in diffs or logs? Any unexpected outbound hosts?
