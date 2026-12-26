# not-for-humans

An agentic engineering playbook for people and the coding agents they run. The environment is set up for how models behave, not for how we like to work.

Last verified: 2026-12-26. Versions, licences and model sizes go stale fast; check the linked source before relying on one.

## Three layers

```mermaid
flowchart BT
  S["1. Substrate: OS, sandbox, network, secrets"] --> I["2. Inner loop: one agent and its verification"]
  I --> O["3. Outer loop: several agents, scheduling, review"]
```

Fix the lower layer before scaling the one above it. Parallel agents on a weak verifier only produce more unchecked work.

| Layer | Start here |
|---|---|
| Substrate | [OS design](01-substrate-os/llm-prior-os-design.md), [sandboxes](01-substrate-os/t3os-vs-cubesandbox.md), [security](01-substrate-os/security.md), [self-hosting](01-substrate-os/self-hosted-deepseek-neon.md) |
| Inner loop | [Inverted pyramid](02-inner-loop-verification/inverted-pyramid-of-trust.md), [artifacts](02-inner-loop-verification/verification-artifacts.md), [guardrails](02-inner-loop-verification/domain-guardrails.md), [context](02-inner-loop-verification/context-management.md) |
| Outer loop | [Patterns](03-outer-loop-orchestration/7-orchestration-patterns.md), [escalation ladder](03-outer-loop-orchestration/coordination-tax-ladder.md), [delegation](03-outer-loop-orchestration/verbatim-delegation.md), [stop rules](03-outer-loop-orchestration/loops-and-stop-rules.md), [when not to](03-outer-loop-orchestration/when-not-to-use-agents.md) |
| Workflows | [Software](04-workflows/software-development.md), [research](04-workflows/research.md), [LLM evals](04-workflows/llm-analysis-and-evals.md), [data science](04-workflows/data-science.md) |
| Tools | [Orchestrators](05-tools-and-frameworks/orchestrators.md), [runtimes](05-tools-and-frameworks/durable-runtimes.md), [data and eval](05-tools-and-frameworks/data-and-eval-tools.md) |
| Reuse | [Audit prompts](prompts/maintenance-audits.md), [local model notes](prompts/local-model-adaptations.md), [templates](templates/) |

Agents: read [llms.txt](llms.txt).

## Getting started

1. Keep your agent transcripts for at least six months. They are the raw material for your evals.
2. Turn recurring agent failures into an eval ([audit prompt 5](prompts/maintenance-audits.md)).
3. Run that eval on your current model before you switch models.
4. Set up an isolated dev VM, then add the database branch hook.
5. Add parallel agents only when the single-agent loop is reliable.

## Licence

- **Documentation and prose:** [MIT + NO CLAUDE (MITNC-1.0)](LICENSE), from [the-shop/mitnc](https://github.com/the-shop/mitnc). MIT-style terms for everyone except Anthropic; source-available, not OSI open source.
- **Templates (`templates/`):** [MIT License](templates/LICENSE), so scripts and compose files can be copied into any repository without downstream licence friction.

Neither licence covers the third-party works linked from this repository.
