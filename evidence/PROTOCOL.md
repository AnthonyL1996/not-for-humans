# Protocol: one agent, a verifier, or three in parallel

Status: draft, not pre-registered, no runs yet. Last verified: 2026-12-27 (simulation figures only).

**Question.** On the same token budget, does a fresh verifier, or do three parallel agents, get more changes accepted than one agent?

## 1. Pre-register

Commit all of this to `evidence/<name>/prereg.md` and tag the commit before the first counted run. Later changes go in a dated "deviations" section, never in place.

- the 20 tasks, setups, prompts, budget, time limit, order seed and analysis below
- model and version, agent tool and version, machine, and the reviewer
- up to three pilot tasks to fix the scripts; these never count

## 2. Tasks

Take the 20 most recent finished tasks from your own history that pass every test below. Taking them in order stops you picking favourites. Record each one you skip and why.

- A **verify command** exits 0 on the real fix and non-zero on the starting commit. Run it both ways.
- The agent cannot see the answer: use a clone that holds only the starting commit, without later history, and no access to the original pull request.
- One person could review it in under 30 minutes, and it needs no production access.
- Mark beforehand whether it splits into parts that share no files. Do not drop tasks that do not split: that cost is part of the question.

The verify command runs outside the agent's sandbox. The agent may see its own tests but not change the grader.

## 3. Setups

| Setup | Rule |
|---|---|
| `one_agent` | One thread until it reports done or the budget ends |
| `agent_verifier` | A builder, then a verifier with fresh context that sees the task, diff and test output, not the builder's reasoning. Loop until it passes or the budget ends |
| `three_parallel` | One of the three splits the work and merges it. Each has its own worktree and database |

- **Same token budget per task for every setup**, counted over all agents, including the verifier and merging. Set it from the pilot and enforce it from outside the agent: allow no new model call once it is used up. Only the call in flight may overshoot, and that run is `budget_exhausted`.
- **Cached input counts in full**, like other input and output. Cache hits depend on timing and provider, so leaving them out would give equal runs unequal budgets. The price: long threads that resend their context use the budget faster, which can favour short parallel ones. So record `tokens_cached` too, and read the result next to cost.
- Same model, tools, base commit, sandbox and time limit.
- At least three repeats per task and setup: 20 x 3 x 3 = 180 runs. Shuffle the order with the recorded seed, so a model or load change does not hit one setup only.

## 4. Measure

| Metric | How |
|---|---|
| Accepted (primary) | Verify exits 0 **and** the reviewer would merge it |
| Cost | Provider's bill or price list on the day, all agents |
| Wall time | From start to the final diff |
| Rework | Times the reviewer sent it back, at most two rounds, inside the same budget |
| Human review time | Timer, including reading and writing comments |

The reviewer gets the diff without the setup name, in shuffled order. Review of repeats gets faster with practice, so record the order and say so. Name the reviewer's role if they also wrote the playbook: that is a conflict of interest.

## 5. Failures

- `budget_exhausted`, `timeout` and `agent_error` are real outcomes. They count as not accepted, with their cost.
- `infra_error` means a fault outside the setup: provider outage, full disk. Decide it from the log before looking at the diff. Keep the row and run the repeat again, at most twice (`attempt` 2 and 3).
- A failed database check, merge conflict or port clash in `three_parallel` is an `agent_error`: isolation is part of that setup.
- If a repeat still has no valid run, exclude the task for **all** setups with `--exclude-task`, and also report the result with it counted as not accepted.
- Never drop a run because its result looks odd.

## 6. Secrets

- Use a sandbox without production credentials, customer data or personal accounts, and a model key limited to this budget.
- Raw logs stay private. Publish a scrubbed copy: run a secret scanner, then have a person read what will be published. Scanners miss things.
- If a secret got into a log, rotate it. Deleting the line is not enough.
- Private code: publish the CSV and task descriptions, and say the logs are withheld.

## 7. Analysis plan

1. **The task is the paired unit.** Average the repeats within each task and setup, then subtract `one_agent` from the other setup within each task. 180 runs are not 180 independent samples.
2. Report the mean difference over tasks, with a percentile bootstrap that resamples **tasks**.
3. Two planned comparisons on `accepted`, so use 97.5% intervals. All other metrics are description.
4. Report every task in a table, and splittable and other tasks apart. That split is description too.
5. Stop at the planned number of runs. Do not look, then add more.

```bash
python3 scripts/summarise.py evidence/<name>/results.csv --expect-tasks 20
```

## 8. What 20 tasks can show

`scripts/power.py` simulates this design with **assumed** numbers. There, a true gain of 20 points is found in under half of the studies, 30 points in about four fifths, and the interval is about 16 points either way. With no true gain, the interval still excludes zero in about **6%** of the studies (`power.py 6000`), more than twice the nominal 2.5%. So for two comparisons, allow for up to about a 12% chance of at least one false finding.

- It can show a large difference, or that costs differ a lot, on **your** tasks with **this** model.
- It cannot show that two setups are equal. "No clear difference" is the right wording then.
- It cannot speak for other repositories, models, languages or team sizes, or say which rule of the playbook helped.
