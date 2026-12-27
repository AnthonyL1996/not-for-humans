# Coordination tax and escalation ladder

Last verified: 2026-12-27

| Task | Setup |
|---|---|
| Simple | One thread |
| Standard feature or notebook | Builder and verifier |
| Several separable modules, or a sweep | Parallel lanes or best of N |
| Major architecture or pipeline | Combined loop |

The ladder is our reading of the evidence below. We have not tested it as a whole.

## Evidence

- [Kim et al. 2025](https://arxiv.org/abs/2512.08296), 260 configurations on six benchmarks: multi-agent performance relative to a single agent ranged from +80.8% on decomposable financial reasoning to -70% on sequential planning. Returns diminish once a single agent is already strong. Fit between task and structure mattered more than agent count.
- [MAST](https://arxiv.org/abs/2503.13657) catalogues 14 multi-agent failure modes across system design, misalignment between agents and task verification, from over 1,600 traces of 7 frameworks.
- [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system) reports that agents use about 4 times the tokens of chat and multi-agent systems about 15 times. These are its own figures. It also says most coding has fewer parts to run in parallel than research has.
- [Lyu et al.](https://arxiv.org/abs/2611.33893) built whole programs from specifications: parallel subagents scored about 1 to 5 points higher at roughly 2.6 to 3.8 times the cost. At equal cost, a single agent matched or beat them.
- [CooperBench](https://arxiv.org/abs/2601.13295), over 600 tasks: two agents working together succeeded about 30% less often than one agent doing both parts.

## Rules

| Rule | Basis | Does not apply when |
|---|---|---|
| Compare with one agent on the same token budget | Follows from the figures above | Only wall time matters and the extra cost is accepted |
| Keep writes single-threaded where files or design choices overlap | Practitioner opinion ([Cognition](https://cognition.com/blog/dont-build-multi-agents), 2025), in line with the -70% above | The lanes share no files or interfaces. Extra agents can always research and review |
| Start with 3 workers, and add more only while accepted changes per unit of cost stay level | Our rule of thumb. The number 3 has no source | Independent items in a sweep, where the limit is your quota and review time |
