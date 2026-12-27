# Data and eval tools

Last verified: 2026-12-26

| Tool | Use | Licence |
|---|---|---|
| [auto-ontology](https://github.com/NVIDIA/auto-ontology) | Drafts an ontology from schemas, metadata and query history for experts to certify; text-to-SQL first | Apache-2.0 |
| [open-code-review](https://github.com/alibaba/open-code-review) | Deterministic file selection and rules plus an LLM agent; line comments. Self-published benchmark; strong models with a clean diff and specialist prompt often suffice unless you need deterministic routing at scale | Apache-2.0 |
| [future-agi](https://github.com/future-agi/future-agi) | Self-hostable tracing, evals, simulations, guardrails. Self-hosted telemetry is on by default and includes staff email addresses; [opting out](https://github.com/future-agi/future-agi#telemetry) still sends one registration without addresses | Apache-2.0 core; `ee/` is enterprise-licensed |
| [browser-use](https://github.com/browser-use/browser-use) | Lets a model drive a browser | MIT |
| [Bombadil](https://github.com/antithesishq/bombadil) | Property-based testing of web and terminal UIs | MIT |
| [SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) | Multi-tier evaluation of agent skills and plugins with quality gates and security scanning | Apache-2.0 |
| [SkillOpt](https://github.com/microsoft/SkillOpt) | Trajectory-driven text-space optimizer for reusable agent skills | MIT |
| [skill-distill](https://github.com/sybil-solutions/skill-distill) | Distills a successful frontier-agent session into a skill an open-weight model can follow | MIT |
| [DSPy](https://github.com/stanfordnlp/dspy) | Programmatic prompt/judge optimization against a metric; born in the weaker-LLM era—mainly useful for tuning small local judges or classifiers, overkill for frontier coding agents | MIT |
| [OpenResearch](https://github.com/alphaXiv/OpenResearch) | Research-agent workflows built on top of coding agents | MIT |
| [agentsview](https://github.com/kenn-io/agentsview) | Local-first session search, analytics, and token statistics across coding agents | MIT |

Whatever you pick, log tokens, cost, tool errors and outcome per run.
