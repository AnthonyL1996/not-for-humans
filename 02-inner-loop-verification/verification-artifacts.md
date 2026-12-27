# Verification artifacts

Last verified: 2026-12-26

A run should leave proof that a reviewer can check without reading the whole diff.

| Change | Artifact |
|---|---|
| UI | Screenshot or video of the changed flow |
| API or library | Test output, plus the failing test from before the fix |
| Performance | Before and after numbers with the command used |
| Experiment | Config, Git SHA, seed, dataset hash, plots, baseline sanity check |
| Data pipeline | Row counts, null ratios, ID overlap, contract results |

Table sources checked 2026-12-27.

| Rule | Basis | Does not apply when |
|---|---|---|
| Break the code once and watch the check turn red | Study: in almost 15 million mutants at Google, teams using mutation testing wrote more and better tests ([Petrović et al.](https://arxiv.org/abs/2103.07189v1)). Doing it by hand, once, is our simplification | The check already failed on the bug it was written for |
| Generate artifacts from a script, not from the agent's description | Practitioner advice. Agents tend to grade their own work too kindly ([Anthropic Labs](https://anthropic.com/engineering/harness-design-long-running-apps), one team) | A judgement no script can record. Mark it as an opinion |
| Leave proof a reviewer can check | Practitioner advice. We know of no study that measures review time saved | The diff is smaller than the proof would be |

This repository applies the first rule to itself: `python3 scripts/mutate.py`.

## Tools

- [Bombadil](https://github.com/antithesishq/bombadil) does property-based testing for web and terminal UIs; [browser-use](https://github.com/browser-use/browser-use) drives a real browser.
- [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) (`MIT`) runs multi-phase security audits with independently verified, machine-readable findings.
- For UI and diagram quality, pair a structured visual spec ([google-labs-code/design.md](https://github.com/google-labs-code/design.md), `Apache-2.0`) with editorial SVG generation ([cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design), `MIT`).
