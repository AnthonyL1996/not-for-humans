# Protocol: do checks and a fresh verifier help Claude Code?

Status: ready for a pilot, not pre-registered, no agent runs yet. [How to run it](agents/README.md). Last verified: 2026-12-27 (Claude Code flags and hooks, cited papers, simulation).

1. Do automated checks that block completion beat the same rules as prose?
2. Does a verifier with fresh context beat a single session?

## 1. Setups

| Setup | What the agent gets |
|---|---|
| `baseline` | Claude Code, one session, no subagents. The repository without its own `CLAUDE.md`, `AGENTS.md` and `.claude` |
| `prompt` | Baseline, plus the check commands and rules as text in `CLAUDE.md`: "all must pass before you finish" |
| `checks` | Baseline, plus the same commands in a [Stop hook](https://code.claude.com/docs/en/hooks). It exits 2 with the errors, so the session goes on |
| `verifier` | Baseline capped at 70% of the money. Then a new session sees only the task and the change, may run what it likes in a copy, and says what is wrong. The builder resumes to fix it. At most two rounds |

`checks` and `prompt` use one list of commands, fixed per repository. Each must pass on the starting commit and on the real fix with its tests, and must not contain or hint at the hidden test. Claude Code ends a turn after eight Stop blocks in a row without a tool call; keep that default and count how often it happens.

**Planned comparisons, only two:** `checks` minus `prompt`, and `verifier` minus `baseline`, on the pass rate. All else is description, including `checks` and `prompt` against `baseline`.

## 2. Tasks

- Take merged changes with tests, newest first. Record each one you skip and why.
- A **hidden verify command** fails before the real fix and passes after it, twice in a row. It runs the whole of each changed test file. For grading, all test and test settings files come from the real fix, so the agent's own test edits do not count.
- The agent gets a copy without later Git history. It has no web tools, and its network reaches only the model API: the fix may be online, also as a newer package.
- **Own and public repositories are reported apart.** The model may have memorised public fixes. Prefer public changes made after its training cutoff, and record both dates.
- **Public candidates, tried on 2026-12-27** with changes merged since 2026-11-01. A change is usable if its own tests fail before the fix and pass after it: sqlglot 10 of 10, pytest 9 of 10, hono 7 of 10.
- Mix both if possible. Do not swap tasks after seeing results.

- The image must not hold a published copy of the project, since a newer release may contain the fix. hono's own development packages brought one in; the runner removes it and refuses an image that has one.
- A person approves each instruction. It comes from the issue or pull request, with code from the real fix cut out.

We wrote a small runner instead of using [Harbor](https://github.com/harbor-framework/harbor) or [SelfBench](https://github.com/mupt-ai/self-bench), because we could not confirm that they pass on our hook and `CLAUDE.md`, or keep a spending limit over all runs. We did not try either.

## 3. One run

```bash
claude -p --model <full model name> --effort high --output-format json < task.md \
  --max-budget-usd <cap> --settings <setup>.json --setting-sources project \
  --strict-mcp-config --permission-prompts none --tools Bash,Read,Edit,Write \
  --allowedTools Bash,Read,Edit,Write --disallowedTools WebFetch,WebSearch
```

- Fix model, `claude --version`, effort and container image. Use an empty home directory, and turn automatic updates off.
- One time limit per run in every setup, 90 minutes over all its calls. Time in hooks and checks counts, so slow checks cost `checks` time.
- Same cap, `budget_usd`, for a whole run in every setup. `verifier` splits it over its sessions.
- [`--max-budget-usd`](https://code.claude.com/docs/en/cli-reference) counts subagents, but rests on Claude Code's own estimate and can overshoot. So keep a ledger outside: add the last `total_cost_usd` of each session, never the sum over resumed calls. Set a USD 200 limit on the API key too, if your provider has one.
- Take tokens from `modelUsage`: `usage` leaves out subagents. The cap is in dollars, so cached input counts at its price. Cache luck can shift a run, which is why `tokens_cached` is recorded.

## 4. Pilot: 3 tasks, 4 setups, 12 runs, at most USD 2 each

It measures cost and proves the wiring. Its runs never count. `preflight` first shows that a failing Stop hook blocks in `-p` mode and that the cap stops a run. Both held for Claude Code 2.1.358 against a fake API. Set the final cap to twice the highest cost of a passing pilot run, at most USD 2.

## 5. Size: fixed by formula before the counted run

- Money `M` = 200 - 20 reserve - pilot cost.
- Block `B` = 1.25 x the summed mean pilot cost of the setups. One block is one task, one repeat, every setup.
- Tasks = the smaller of tasks ready and `M / (2B)`, rounded down. If tasks run out first, repeats = `M / (tasks x B)`, at most 5. Otherwise 2.
- Money for fewer than 20 tasks? Run only `checks` and `prompt`, and leave the verifier for later. Still fewer than 20? Run it, but claim only description.

`python3 scripts/power.py --tasks 40 --spent 18 --costs <four means>` applies this. More tasks help more than more repeats, but one run says little: [Bjarnason et al.](https://arxiv.org/abs/2602.07150) saw single-run scores differ by 2 to 6 points for the same agent.

What it can show, simulated with **assumed** task difficulty (`power.py --table`). Cells: how often the interval excludes zero.

| Tasks | Repeats | Interval | No effect | +20 points | +30 | +40 |
|---|---|---|---|---|---|---|
| 20 | 2 | 97.5% | 4% | 34% | 60% | 84% |
| 40 | 2 | 97.5% | 4% | 57% | 89% | 99% |
| 20 | 2 | 95% | 6% | 42% | 68% | 89% |

So USD 200 finds **large** effects only. At an average of USD 0.65 per run it buys about 23 tasks with all four setups. At USD 2 it buys no test at all: then we can report cost, time and each task's outcome, but not which setup is better. A false alarm is somewhat more likely than the nominal 2.5% or 5%.

## 6. Pre-register, run, stop

Commit tasks, prompts, check lists, cap, size, seed, versions and this page to `evidence/<name>/`, and tag it before the first counted run. Later changes go in a dated "deviations" list. Shuffle blocks, and setups within a block. Stop at the planned size, or between two blocks when the ledger could pass USD 200. Never look at results and then add runs.

- `budget_exhausted`, `timeout` and `agent_error` count as not passed, with their cost. Any run that ends above its cap is `budget_exhausted`. A prompt that is too long for the model is the agent's failure too.
- `infra_error` is a fault outside the setup. A usage limit of the subscription is one. Judge it before you see the outcome. Keep the row and retry at most twice. If it stays broken, use `--exclude-task` and say so.
- No production secrets or customer data in the container. Scan logs, have a person read them, then publish. If a secret leaks into a log, rotate it.

## 7. Analysis

**Primary: `passed`**, the hidden command exits 0. Repeats are averaged per task, setups are compared within a task, and the bootstrap resamples **tasks**. A person who does not know the setup also judges a pre-registered random sample: would you merge this? Passing tests is not enough for that.

```bash
python3 scripts/summarise.py evidence/<name>/results.csv --expect-tasks <N>
```

Publish whatever comes out. It speaks for these repositories, this model and this version. "No clear difference" does not mean equal.

## Later, optional: parallel agents

Not part of this budget. Others measured it: at equal cost a single agent [matched or beat](https://arxiv.org/abs/2611.33893) subagents on whole programs, and [CooperBench](https://arxiv.org/abs/2601.13295) reports about 30% lower success for two agents working together.
