# Coordination tax and escalation ladder

Last verified: 2026-12-26

| Task | Setup |
|---|---|
| Simple | One thread |
| Standard feature or notebook | Builder and verifier |
| Several separable modules, or a sweep | Parallel lanes or best of N |
| Major architecture or pipeline | Combined loop |

## Evidence

- [Kim et al.](https://arxiv.org/abs/2512.08296), 260 configurations: multi-agent performance relative to a single agent ranged from +80.8% on decomposable financial reasoning to -70% on sequential planning. Returns diminish once a single agent is already strong. Fit between task and structure mattered more than agent count.
- [MAST](https://arxiv.org/abs/2503.13657) catalogues 14 multi-agent failure modes across system design, misalignment between agents and task verification.
- [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system) reports that agents use about 4 times the tokens of chat and multi-agent systems about 15 times.

## Rules

- Compare any multi-agent setup with one agent given the same token budget.
- Keep writes single-threaded where files overlap. Extra agents can research and review.
- Start with 3 workers. Raise the number only if accepted changes per unit of cost stay level.
