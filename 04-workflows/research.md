# Research

Last verified: 2026-12-28

1. Write the question, metric, and stop condition before running anything.
2. **Avoid search smuggling** ([Dan Shapiro](https://www.danshapiro.com/blog/2026/12/search-smuggling/)): before running targeted queries, ask *"could the opposite answer have turned up in this search?"* Enumerate the full population first (catalogue, directory, date range, or full disk/log space) so guessed search terms do not silently bias your evidence.
3. **Parallelize research even when implementation is sequential:** Fan out cheap/fast researchers across distinct angles (literature, practitioner blogs, competing implementations), then have one strong model read all full reports before prototyping.
4. Ask two or more model families to attack the design before writing experiment code.
5. Delegate with [verbatim instructions or raw pointers](../03-outer-loop-orchestration/verbatim-delegation.md) so methodology does not drift.
6. Every run emits a machine-readable manifest plus plots and a baseline sanity check.
7. A cold, fresh-context agent tries to refute each conclusion and checks every citation against its primary source.
8. Record negative results in the repo so the next session does not repeat them.

## Minimal experiment artifact manifest

Write this from the runner script at the end of every experiment—never hand-typed by the agent:

```json
{
  "git_sha": "a1b2c3d",
  "config_sha256": "e3b0c442...",
  "dataset_sha256": "9f86d081...",
  "seed": 42,
  "command": "python run_exp.py --config configs/ablation_b.yaml",
  "baseline_metric": 0.712,
  "experiment_metric": 0.748,
  "sanity_checks": { "shuffled_label_auc": 0.503, "passed": true }
}
```

If `shuffled_label_auc` is far from `0.50` beyond sampling noise, stop and look for a pipeline bug. A value near `0.50` does not rule out target leakage or duplicate rows.
