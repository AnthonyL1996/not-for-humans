# Domain guardrails

Last verified: 2026-12-27

| Domain | Silent failure | Mechanical check |
|---|---|---|
| Software | Test edited to pass, broken module boundary | Diff alarm on tests and CI config, dependency linter |
| Parsers and scoring | Unhandled input shape | [Hypothesis](https://hypothesis.readthedocs.io/) fuzzing, strict [Pydantic](https://docs.pydantic.dev/) schemas |
| Data science | Leakage, join duplication, bad imputation | [Pandera](https://pandera.readthedocs.io/) contracts, row-count bounds, train/test ID overlap of zero |
| Research | Method drifts from the plan | Frozen config, verbatim instructions, pre-registered metric |
| Evals | Model has seen the test set | Private held-out tasks |
