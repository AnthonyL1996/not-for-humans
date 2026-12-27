# Software development

Last verified: 2026-12-26

- Default: [builder and verifier](../03-outer-loop-orchestration/7-orchestration-patterns.md).
- Parallel lanes only for cleanly separated modules, each with its own worktree and database ([how](../03-outer-loop-orchestration/running-parallel-agents.md)).
- Enforce module boundaries with lint rules whose error messages tell the agent what to use instead.
- Pull requests carry [verification artifacts](../02-inner-loop-verification/verification-artifacts.md).
- Reviewers, one concern each: security and auth, edge cases, query efficiency, simplicity.
- A person decides on merge. Passing tests is not the same as mergeable: in a [METR review](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) of 296 agent PRs that passed the grader, its pass rate was about 24 points above maintainers' merge rate, after adjusting for how often they merged human patches.

## Example: lint error as a steering prompt

Instead of adding a paragraph to `AGENTS.md` telling agents not to import the DB client in UI code, enforce it with an actionable message. CI runs this rule with ESLint 8.

This is the `.eslintrc.json` format; with flat config, put the same `files` and `rules` in `eslint.config.js`.

```json
{
  "overrides": [{
    "files": ["src/routes/**", "src/ui/**"],
    "rules": {
      "no-restricted-imports": ["error", {
        "patterns": [{
          "group": ["**/db/client*", "**/db/client/**"],
          "message": "Do not import db/client in routes or UI. Call a typed repository helper in src/data/ instead."
        }]
      }]
    }
  }]
}
```

*(For CommonJS files, also enforce ESM-only or ban `require()` so `no-restricted-imports` cannot be bypassed.)*

## Pre-merge check

Flag any PR where the agent modified test assertions, linter configs, or CI workflows—those diffs require explicit human sign-off. For concrete JVM/Kotlin/Spring Boot (`ArchUnit`, `Konsist`, `Testcontainers`), JS/TS/React (`Oxlint`, `Knip`, `Playwright`), and IaC/fast-CI (`OpenTofu`, `Conftest`, `Dagger`) gates, see [stack guardrails](../02-inner-loop-verification/stack-guardrails.md).
