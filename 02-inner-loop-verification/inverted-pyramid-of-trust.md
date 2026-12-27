# Inverted pyramid of trust

Last verified: 2026-12-26

From Lauren Tan's talk [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine): automating a sloppy coding loop only produces more slop. Put corrections in the most reliable place available.

| Trust | Layer | What it looks like |
|---|---|---|
| Most | Codebase and API design | Clear boundaries, one obvious way to do things, dead code deleted |
| | Static checks | Types, dependency linters, custom lints, tests, CI |
| | Runtime and formal verification | Verification CLIs, property-based tests, contracts |
| Least | Prose | Rules, skills, `AGENTS.md` |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/inverted-pyramid-dark.svg">
  <img alt="Inverted pyramid of trust: codebase and API design at the wide top, then static checks, runtime verification, and prose rules at the narrow bottom" src="../assets/diagrams/inverted-pyramid-light.svg" width="100%">
</picture>

Human review comes after all of these. The order is a practitioner's opinion, not a measured ranking. Table sources checked 2026-12-27.

| Rule | Basis | Does not apply when |
|---|---|---|
| Clean up bad patterns: agents copy them | One team's experience ([OpenAI](https://openai.com/index/harness-engineering/)) | Throwaway code |
| Write lint errors as instructions: name the cause and the helper to use | One team's experience ([OpenAI](https://openai.com/index/harness-engineering/)). Tested [example](../04-workflows/software-development.md) | The rule has many valid exceptions; a noisy lint gets switched off |
| When a mistake repeats, add a check before adding a sentence to `AGENTS.md` | Practitioner advice (the talk above) | No program can decide it, such as naming or tone |
| Keep context files short | Study: see the next section | Unusual commands and conventions, which the study found worth stating |

## Keep context files short

A [2026 study](https://arxiv.org/abs/2602.11988) found that repository context files did not generally raise task success and added over 20% to inference cost. Agents did follow them, and repository overviews did not help. Write down only what the agent cannot infer, such as non-standard commands and conventions. If you believe a longer file helps your repository, measure it.
