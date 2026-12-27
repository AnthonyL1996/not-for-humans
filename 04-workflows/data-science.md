# Data science

Last verified: 2026-12-27

Use builder and verifier, with the verifier hunting for silent bugs that still produce plausible-looking metrics:

- train/test and target leakage
- imputation or scaling fitted on the full dataset before splitting
- joins that silently duplicate rows
- metrics computed on the wrong split or with mismatched IDs

Keep scratch data on disk (not `tmpfs`). Delete dead experiment scripts aggressively so agents do not copy sloppy patterns.

## Example: mechanical leakage and join invariants

Run these assertions in CI and before training—never rely on the agent's summary:

```python
import pandas as pd
import pandera.pandas as pa

FeatureSchema = pa.DataFrameSchema({
    "entity_id": pa.Column(int, nullable=False, unique=True),
    "target": pa.Column(float, nullable=False, coerce=True),
    "feature_x": pa.Column(float, nullable=True, checks=pa.Check(lambda s: s.isna().mean() <= 0.05, ignore_na=False)),
})

def assert_clean_split(train: pd.DataFrame, test: pd.DataFrame, before_join_rows: int) -> None:
    FeatureSchema.validate(train)
    FeatureSchema.validate(test)
    assert len(train) + len(test) == before_join_rows, "Join changed row count"
    overlap = set(train["entity_id"]).intersection(test["entity_id"])
    assert not overlap, f"Train/test ID leakage detected: {len(overlap)} shared IDs"
```
