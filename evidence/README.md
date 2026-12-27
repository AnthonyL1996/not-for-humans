# Evidence

Last verified: 2026-12-27.

| Question | Status |
|---|---|
| Does one database per worktree prevent wrong test results? | **Yes, in a synthetic benchmark:** 212 of 240 wrong when shared, 0 of 240 when isolated. [Result, limits and raw data](isolation/README.md) |
| Do blocking checks beat the same rules as prose? Does a fresh verifier help? | **No agent runs yet.** [Protocol](PROTOCOL.md) for Claude Code within USD 200 |
| Do parallel agents get more done? | Not planned now. The protocol cites two studies |

So we have one result on infrastructure and none on agents. Whether the playbook as a whole improves an agent's work is not measured.

| File | What it is |
|---|---|
| [isolation/DESIGN.md](isolation/DESIGN.md) | Benchmark design, written before the counted run |
| [schema.json](schema.json) | Columns of the agent results CSV, one row per run |
| [summarise.py](../scripts/summarise.py) | Paired differences with a bootstrap over tasks. Refuses runs over budget, missing attempts and, with `--expect-tasks`, missing tasks |
| [power.py](../scripts/power.py) | Turns pilot cost into a plan and simulates what it can show |

`tests/fixtures/synthetic-results.csv` is made-up data that tests the script. It is not a result, and the script prints a warning above it. Agent results will be published whatever they show.
