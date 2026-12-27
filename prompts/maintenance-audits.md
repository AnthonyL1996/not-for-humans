# Maintenance audit prompts

Last verified: 2026-12-26

Adapted from the ten maintenance audits in [Theo's thread](https://x.com/theo/status/2136193752117252340): the topics and order are Theo's, the prompts are reworded with added safety limits. Replace `<N>` with your worker limit, and append to every prompt: `Stop after <K> pull requests or <budget>, then report what is left.`

### 1. History retention (run first)
> Audit all coding-agent configs on this machine (OpenCode, Codex, Claude Code, Antigravity, etc.). Verify transcript retention is at least 180 days. Report current settings and exact config edits needed; ask before modifying files.

### 2. Compute bottlenecks
> Inspect the last 90 days of agent transcripts for this repo and find where CPU, RAM, or disk I/O stalled runs. Propose fixes ranked by gain and merge risk (low/medium/high) with before/after measurements. Open draft PRs prefixed `[COMPUTE]` for low-risk wins only. Do not auto-merge.

### 3. Slow tool calls
> Profile the slowest repeated tool calls, builds, and scripts in recent agent logs. Identify anything that can be sped up >=5x without changing behaviour. Measure baseline and new wall time with the exact command used. Open one small PR per verified win prefixed `[TOOL-SPEED]`.

### 4. Hidden 10x runtime win
> Measure current startup, hot-path latency, memory, and DB round-trips first—no claim without a baseline number. Use up to `<N>` parallel workers in separate worktrees, each with its own database, to investigate and test candidates under bad conditions (large payloads, slow network, cold cache). Open PRs prefixed `[10X-HUNT]` with before/after numbers and risk rank.

### 5. History to evals (highest priority before switching models)
> Mine agent transcripts across this repo for recurring failure modes. Convert them into a deterministic eval suite that reproduces each failure on the current setup. Only after confirming failures reproduce, iterate on `AGENTS.md`, skills, and lint rules to raise the score. Report baseline vs. post-fix pass rates.

### 6. Adversarial slop audit (report only)
> Pass 1: Catalogue LLM slop patterns (tests that cannot fail, no-op wrappers, dead shims, redundant comments, duplicated helpers) and scan every source and test file. Pass 2: Give every finding to a fresh-context agent whose job is to prove the code *is* needed (check configs, dynamic imports, build scripts). Output a deduplicated report with line counts, risk, and real bugs found. Change no code yet.

### 7. Cloud and database cost/latency audit
> Find repeated DB queries, over-fetching, missing caches, oversized payloads, noisy logs, and redundant background jobs. Have a fresh-context agent try to refute each finding before coding. Open one PR per surviving win with before/after numbers. Never touch billing, auth, migrations, or data deletion without explicit approval.

### 8. Stale PR and issue triage (approval required)
> Compare open PRs and issues against `main`, recent commits, and closed items. Ignore anything touched by a maintainer in the last 7 days. Flag fixed, duplicate, or out-of-scope items. Output totals, 15–20 examples (including lowest-confidence ones), and 3 draft comments. Close nothing until approved.

### 9. Slow and flaky test purge
> Run the test suite 10 times to measure wall time and flake rate. Cross-check 30 days of CI failures to protect tests that caught real regressions. Classify remaining tests as keep, trim, or delete (tests that cannot fail, duplicate static types, or test the framework). Open one PR with before/after timing and flake stats.

### 10. Faster CI
> Profile CI stages and identify safe splits or parallelization targeting a 2x–4x wall-time drop. Open draft PRs prefixed `[CI-WIN]` stating: (1) per-run time saved, (2) estimated 30-day savings, and (3) merge risk, ranked high-win/low-risk first.

## Extra security checks to append to any audit
- Verify every newly added dependency exists, matches the intended package, and is pinned in the lockfile.
- Flag any diff touching test assertions, graders, or CI workflow files.
- Scan diffs and logs for secrets or unexpected outbound network hosts.
