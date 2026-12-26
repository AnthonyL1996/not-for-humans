# Data science

Builder and verifier, with the verifier hunting for silent bugs:

- train/test and target leakage
- imputation fitted on the full dataset
- joins that duplicate rows
- metrics computed on the wrong split

Enforce data contracts and invariants (row-count bounds, null ratios, zero ID overlap). Keep scratch data on disk. Delete dead experiment scripts so agents do not copy them.
