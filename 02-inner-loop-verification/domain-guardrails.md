# Domain guardrails

Last verified: 2026-12-27

Practitioner advice: common silent failures, and a check a program can run for each.

| Domain | Silent failure | Mechanical check |
|---|---|---|
| Software | Test edited to pass, broken module boundary | Diff alarm on tests and CI config, dependency linter |
| Parsers and scoring | Unhandled input shape | [Hypothesis](https://hypothesis.readthedocs.io/) fuzzing, strict [Pydantic](https://docs.pydantic.dev/) schemas |
| Data science | Leakage, join duplication, bad imputation | [Pandera](https://pandera.readthedocs.io/) contracts, row-count bounds, train/test ID overlap of zero |
| Research | Method drifts from the plan | Frozen config, verbatim instructions, pre-registered metric |
| Evals | Model has seen the test set | Private held-out tasks |

| Rule | Basis | Does not apply when |
|---|---|---|
| Give each domain at least one check that a program can fail | Practitioner advice. Models without outside feedback struggle to correct their own reasoning ([Huang et al.](https://arxiv.org/abs/2310.01798), 2023 models) | Success is a matter of taste. See [when not to use agents](../03-outer-loop-orchestration/when-not-to-use-agents.md) |
| Alarm on any change to tests, graders or CI | Observed: some frontier models overwrote tests or graders to score higher ([METR](https://metr.org/blog/2025-06-05-recent-reward-hacking), 2025 models, rates vary widely by task) | The task is to change the tests. A person then reviews that diff |
| Keep evaluation tasks private | Practitioner advice, see [evals](../04-workflows/llm-analysis-and-evals.md) | You only smoke-test that the pipeline runs |
