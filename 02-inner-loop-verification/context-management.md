# Context management

Last verified: 2026-12-26

A large context window is a limit, not a target. Table sources checked 2026-12-27.

| Rule | Basis | Does not apply when |
|---|---|---|
| Keep the context small | Study: 18 models became less reliable as input grew, on simple controlled tasks ([Chroma](https://www.trychroma.com/research/context-rot)). Real coding work was not tested | The agent needs the whole file or log to be correct |
| Keep progress in files and Git, so a fresh session can resume | One team's experience: state survives in files, and work resumes from checkpoints ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)) | The task fits in one short session |
| Start a fresh context per subtask | Practitioner advice. [Anthropic Labs](https://anthropic.com/engineering/harness-design-long-running-apps) used resets, then dropped them for a newer model | The subtask depends on decisions that exist only in the current session. Write those down first |
| Pass file paths, test output and diffs, not transcripts | One team's experience ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)) | Parallel builders make linked design choices. [Cognition](https://cognition.com/blog/dont-build-multi-agents) argues they need the full history |

## Tooling to keep context clean

Prefer indexed retrieval over lossy CLI output compressors—aggressive stdout stripping can hide the exact stack trace or failing line an agent needs to debug. Only add context middleware when measurements show raw tool output is actually hurting performance.

- [context-mode](https://github.com/mksglu/context-mode) (`ELv2`, source-available): keeps genuinely huge tool outputs (build logs, giant JSON) out of context while keeping full text searchable in local SQLite FTS5; unnecessary for normal commands.
- [code-review-graph](https://github.com/tirth8205/code-review-graph) (`MIT`): local-first code intelligence graph (MCP/CLI); mainly useful on massive monorepos or smaller local models with tight KV budgets—frontier models with `rg`/LSP rarely need a pre-built index.
- [agentsview](https://github.com/kenn-io/agentsview) (`MIT`): local-first transcript search and token analytics across coding agents (useful for [audit prompts 1–5](../prompts/maintenance-audits.md)).
