# not-for-humans

**A playbook for running coding agents reliably, especially several in parallel. Its core rules say what they rest on, and its checks have been broken on purpose to prove that they work.**

- **Isolation, measured.** In a synthetic benchmark, workers that shared one database got wrong test results in 212 of 240 runs. With one database per worktree: 0 of 240. [Data, script and limits](evidence/isolation/README.md)
- **40 rules, each with its basis.** A study, one team's experience, our own benchmark or plain opinion, plus when the rule does not apply. [Start with parallel agents](03-outer-loop-orchestration/running-parallel-agents.md)
- **Checks that are themselves checked.** [mutate.py](scripts/mutate.py) breaks this repository in 51 ways, from a dead link to a cleanup that deletes commits. The checks catch every one.
- **A tool you can run.** [workers.sh](examples/parallel/README.md) starts N isolated agents, refuses to start if any database check fails, and never removes a worktree whose `HEAD` holds commits that no branch or tag has.

It is for developers who already use coding agents and want fewer bad changes, or who want to go from one agent to a few.

**Limits.** The benchmark is synthetic and used no agent: it shows what goes wrong when workers share a database, not how often. Whether the playbook makes agents better is not measured yet. The [protocol](evidence/PROTOCOL.md) for that is ready.

Last verified: 2026-12-27. Each page has its own date.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/three-layers-dark.svg">
  <img alt="The stack from bottom to top: compute and isolated state, a plain Linux substrate, the inner verification loop, and outer loop orchestration" src="assets/diagrams/three-layers-light.svg" width="100%">
</picture>

## Core rules

1. **Make one agent reliable first.** More agents on a weak check produce more unchecked work. [Loops and stop rules](03-outer-loop-orchestration/loops-and-stop-rules.md)
2. **Prefer checks to instructions.** In [one study](https://arxiv.org/abs/2602.11988), context files did not generally raise task success and added over 20% to cost. [Inverted pyramid](02-inner-loop-verification/inverted-pyramid-of-trust.md)
3. **Prove that a check can fail.** Break the code once and watch it turn red. [Verification artifacts](02-inner-loop-verification/verification-artifacts.md)
4. **Do not let the builder grade itself.** Use a program, or a verifier with fresh context. [Patterns](03-outer-loop-orchestration/7-orchestration-patterns.md)
5. **Go parallel only when the work splits.** [Kim et al.](https://arxiv.org/abs/2512.08296) measured from +80.8% on work that splits to -70% on sequential planning. [Escalation ladder](03-outer-loop-orchestration/coordination-tax-ladder.md)
6. **Isolate every worker, or do not start it.** Own worktree, ports and database. In [our benchmark](evidence/isolation/README.md), that removed every wrong result. [Running parallel agents](03-outer-loop-orchestration/running-parallel-agents.md)
7. **Put limits below the model.** A prompt is not a security boundary. [Security](01-substrate-os/security.md)
8. **Count accepted changes per unit of cost**, not pull requests. [Measure](03-outer-loop-orchestration/running-parallel-agents.md#6-measure)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/escalation-ladder-dark.svg">
  <img alt="Flowchart that sends a task to no agent loop, a single thread, a builder with a fresh verifier, parallel lanes, or a combined loop" src="assets/diagrams/escalation-ladder-light.svg" width="100%">
</picture>

## Getting started

1. Pick one repository and write down the command that must exit 0. Put it in [AGENTS.md](templates/AGENTS.md.template).
2. Run one agent in a disposable VM or sandbox, without production secrets.
3. When a mistake repeats, add a check for it. Collect the failures as your own eval ([audit prompt 5](prompts/maintenance-audits.md)). That needs old transcripts: keep them for about six months, limit who can read them, and scrub secrets and customer data.
4. Add a fresh verifier for work that one agent does not get right reliably.
5. Then try three workers with [workers.sh](examples/parallel/README.md), on work that splits. Compare with one agent on the same budget.

## Map

| Part | Pages |
|---|---|
| **01 Substrate** | [OS design](01-substrate-os/llm-prior-os-design.md), [t3os or CubeSandbox](01-substrate-os/t3os-vs-cubesandbox.md), [security](01-substrate-os/security.md) |
| **02 Inner loop** | [Inverted pyramid](02-inner-loop-verification/inverted-pyramid-of-trust.md), [verification artifacts](02-inner-loop-verification/verification-artifacts.md), [domain guardrails](02-inner-loop-verification/domain-guardrails.md), [stack guardrails](02-inner-loop-verification/stack-guardrails.md), [context](02-inner-loop-verification/context-management.md) |
| **03 Outer loop** | [Seven patterns](03-outer-loop-orchestration/7-orchestration-patterns.md), [escalation ladder](03-outer-loop-orchestration/coordination-tax-ladder.md), [parallel agents](03-outer-loop-orchestration/running-parallel-agents.md), [delegation](03-outer-loop-orchestration/verbatim-delegation.md), [stop rules](03-outer-loop-orchestration/loops-and-stop-rules.md), [when not to use agents](03-outer-loop-orchestration/when-not-to-use-agents.md) |
| **04 Workflows** | [Software](04-workflows/software-development.md), [data science](04-workflows/data-science.md), [research](04-workflows/research.md), [LLM evals](04-workflows/llm-analysis-and-evals.md) |
| **Reuse** | [Audit prompts](prompts/maintenance-audits.md), [AGENTS.md template](templates/AGENTS.md.template), [parallel example](examples/parallel/README.md) |
| **Evidence** | [Status](evidence/README.md), [isolation benchmark](evidence/isolation/README.md) ([design](evidence/isolation/DESIGN.md)), [agent protocol](evidence/PROTOCOL.md) |

Agents start at [llms.txt](llms.txt). Editing rules are in [AGENTS.md](AGENTS.md).

## Sister repositories

- [worktree-db](https://github.com/AnthonyL1996/worktree-db): one database per Git worktree. MIT.
- [agent-field-guide](https://github.com/AnthonyL1996/agent-field-guide): dated reference on tools, datasets, self-hosting and security.

## Licence

- **All but `templates/`:** [MIT + NO CLAUDE (MITNC-1.0)](LICENSE), source-available and not OSI open source. Anthropic, its affiliates and anyone acting for them get no rights. Everyone else gets MIT-style rights, must keep the notice and Section 2, and may not knowingly pass the work to an excluded party. Using it with your own tools, including Claude, for your own purposes is allowed (Section 2(c)).
- **`templates/`:** [MIT](templates/LICENSE).

The text is [version 1.0 from the-shop/mitnc](https://github.com/the-shop/mitnc/blob/v1.1/versions/MITNC-1.0/LICENSE). Diagrams follow [diagram-design](https://github.com/cathrynlavery/diagram-design). Linked third-party work has its own licences.
