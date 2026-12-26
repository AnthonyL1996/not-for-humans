# Inverted pyramid of trust

Last verified: 2026-12-26

From Lauren Tan's talk [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine): automating a sloppy coding loop only produces more slop. Put corrections in the most reliable place available.

| Trust | Layer | What it looks like |
|---|---|---|
| Most | Codebase and API design | Clear boundaries, one obvious way to do things, dead code deleted |
| | Static checks | Types, dependency linters, custom lints, tests, CI |
| | Runtime and formal verification | Verification CLIs, property-based tests, contracts |
| Least | Prose | Rules, skills, `AGENTS.md` |

Human review comes after all of these.

- Agents copy the patterns already in the repository, including the bad ones.
- Write lint errors as instructions: name the cause and the helper to use.
- When an agent repeats a mistake, look for a check that would stop it before adding a sentence to `AGENTS.md`.
- Spend real tokens on verification.

## Keep context files short

A [2026 study](https://arxiv.org/abs/2602.11988) found that repository context files did not generally raise task success and added over 20% to inference cost. Agents did follow them, and repository overviews did not help. Write down only what the agent cannot infer, such as non-standard commands and conventions.
