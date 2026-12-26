# Loops and stop rules

No objective verifier, no loop. Without an independent gate the agent grades its own work.

Declare these before starting:

```text
GOAL:    one sentence including the success condition
VERIFY:  exact command; exit 0 passes
STATE:   where progress lives (commits, files)
STOP:    VERIFY passes, or N iterations, or a token budget
ON STOP: what changed, what still fails, what was skipped
```

- Prove one run by hand before looping it, and loop it reliably before scheduling it.
- A self-assigned score such as "8/10" is not a gate.
- Track cost per accepted change. If most attempts are rejected, fix the prompt or the gate.
- Do not auto-merge or auto-push from an unattended loop. Open a pull request and stop.
