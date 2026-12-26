# Context management

Last verified: 2026-12-26

Across 18 models, performance became less reliable as input grew, even on simple tasks ([Chroma, Context Rot](https://www.trychroma.com/research/context-rot)). A large context window is a limit, not a target.

- Keep progress in files and Git, so a fresh session can resume.
- Give each subtask a fresh context.
- Pass artifacts (file paths, test output, diffs) between agents instead of transcripts.
- Verify with a fresh context that has not seen the builder's reasoning.

## Tooling to keep context clean

Prefer indexed retrieval over lossy CLI output compressors—aggressive stdout stripping can hide the exact stack trace or failing line an agent needs to debug.

- [context-mode](https://github.com/mksglu/context-mode) (`ELv2`, source-available): keeps verbose tool output out of context while keeping the full text searchable in local SQLite FTS5.
- [code-review-graph](https://github.com/tirth8205/code-review-graph) (`MIT`): local-first code intelligence graph (MCP/CLI) so agents read only relevant symbols.
- [agentsview](https://github.com/kenn-io/agentsview) (`MIT`): local-first transcript search and token analytics across coding agents (useful for [audit prompts 1–5](../prompts/maintenance-audits.md)).
