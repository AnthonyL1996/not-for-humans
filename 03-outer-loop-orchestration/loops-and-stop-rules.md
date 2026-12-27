# Loops and stop rules

Last verified: 2026-12-27

No objective verifier, no loop. Without an independent gate the agent grades its own work.

Declare these before starting:

```text
GOAL:    one sentence including the success condition
VERIFY:  exact command; exit 0 passes
STATE:   where progress lives (commits, files)
STOP:    VERIFY passes, or N iterations, or a token budget
ON STOP: what changed, what still fails, what was skipped
```

| Rule | Basis | Does not apply when |
|---|---|---|
| No objective verifier, no loop | Study: models struggled to correct their own reasoning without outside feedback, and sometimes got worse ([Huang et al.](https://arxiv.org/abs/2310.01798), 2023 models) | A person judges every round |
| A self-assigned score such as "8/10" is not a gate | One team's experience: agents praise their own work ([Anthropic Labs](https://anthropic.com/engineering/harness-design-long-running-apps)) | The score only sorts work for a person to read |
| Set a limit on iterations and tokens | Practitioner advice | Never: always set one |
| Do one run by hand before looping, and loop before scheduling | Practitioner advice | A tiny loop you watch from start to end |
| Track cost per accepted change; if most attempts are rejected, fix the prompt or the gate | Practitioner advice | Exploration, where most attempts should fail |
| Do not auto-merge or auto-push from an unattended loop. Open a pull request and stop | Practitioner advice. Passing tests is not the same as mergeable: see [software](../04-workflows/software-development.md) | Reversible, narrow changes behind a strong gate, such as lockfile updates you have chosen to automate |
