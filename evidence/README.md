# Evidence

Last verified: 2026-12-27.

| Question | Status |
|---|---|
| Can a shared database make parallel test results wrong, and does one per worktree prevent it? | **Demonstrated, on a workload built to collide.** Shared: at least one wrong result in every round. One per worktree: 0 wrong results in 240 worker runs. [Data and faults](isolation/README.md) |
| Do blocking checks beat the same rules as prose? Does a fresh verifier help? | **No agent runs yet.** [Protocol](PROTOCOL.md) and [runner](agents/README.md) for Claude Code within USD 200 |
| Do parallel agents get more done? | Not planned now. The protocol cites two studies |

**The playbook has no measured result about its method.** The demonstration says nothing about agents, speed or how often this happens in real projects.

| File | What it is |
|---|---|
| [isolation/DESIGN.md](isolation/DESIGN.md) | Design of the demonstration, written before the counted run |
| [schema.json](schema.json) | Columns of the agent results CSV, one row per run |
| [summarise.py](../scripts/summarise.py) | Paired differences with a bootstrap over tasks. Refuses runs over budget, missing attempts and, with `--expect-tasks`, missing tasks |
| [power.py](../scripts/power.py) | Turns pilot cost into a plan and simulates what it can show |

`tests/fixtures/synthetic-results.csv` is made-up data that tests the script. It is not a result, and the script prints a warning above it. Agent results will be published whatever they show.
