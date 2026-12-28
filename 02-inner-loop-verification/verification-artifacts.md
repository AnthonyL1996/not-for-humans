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

- Generate artifacts from a script, not from the agent's description of what happened.
- **Test the real deliverable, not a proxy:** Run the CLI instead of mocking it; inspect the rendered page, image, or video instead of reading HTML source.
- A check that cannot fail is not evidence. Break the code once and watch it turn red.
- [Bombadil](https://github.com/antithesishq/bombadil) does property-based testing for web and terminal UIs; [browser-use](https://github.com/browser-use/browser-use) drives a real browser.
- [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) (`MIT`) runs multi-phase security audits with independently verified, machine-readable findings.
- For UI and diagram quality, pair a structured visual spec ([google-labs-code/design.md](https://github.com/google-labs-code/design.md), `Apache-2.0`) with editorial SVG generation ([cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design), `MIT`).
