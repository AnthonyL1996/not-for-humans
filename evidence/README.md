# Evidence

**No runs yet.** We have not measured whether this playbook improves results. Last verified: 2026-12-27. The rules rest on outside studies and practitioner advice, as each page says.

| File | What it is |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | How the first comparison will be run, fixed before any run |
| [schema.json](schema.json) | Columns of the results CSV, one row per run |
| [summarise.py](../scripts/summarise.py) | Paired differences with a bootstrap interval over tasks |
| [power.py](../scripts/power.py) | Simulation behind the "what 20 tasks can show" section |

`tests/fixtures/synthetic-results.csv` is made-up data that tests the script. It is not a result, and the script prints a warning above it. The script refuses runs over budget, missing attempts and, with `--expect-tasks`, missing tasks.

When results exist, this page will link the pre-registration commit, the CSV, the scrubbed logs and the summary. They will be published whatever they show, including if parallel agents lose.
