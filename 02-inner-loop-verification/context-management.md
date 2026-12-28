# Context management

Last verified: 2026-12-26

Across 18 models, performance became less reliable as input grew, even on simple tasks ([Chroma, Context Rot](https://www.trychroma.com/research/context-rot)). A large context window is a limit, not a target.

- Keep progress in files and Git, so a fresh session can resume.
- Give each subtask a fresh context.
- Pass artifacts (file paths, test output, diffs) between agents instead of transcripts.
- Verify with a fresh context that has not seen the builder's reasoning.
- **Recover raw intent after compaction:** Compaction summaries frequently drop, soften, or reverse user decisions (anecdotally 76% of 41 audited compactions in [jjpstack](https://github.com/joshp123/jjpstack)). After compaction, re-read the user's raw messages from the session transcript before resuming.
- **Warn on truncated shell output:** Agents routinely pipe commands through `head`, `tail`, `sed -n`, `2>/dev/null`, or `|| true` and then claim "none" or "clean" from the sample. Attach [cut-output-hook.py](../templates/cut-output-hook.py) so a one-line reminder arrives alongside truncated output.

## Tooling to keep context clean

Prefer indexed retrieval over lossy CLI output compressors—aggressive stdout stripping can hide the exact stack trace or failing line an agent needs to debug. Only add context middleware when measurements show raw tool output is actually hurting performance.

- [context-mode](https://github.com/mksglu/context-mode) (`ELv2`, source-available): keeps genuinely huge tool outputs (build logs, giant JSON) out of context while keeping full text searchable in local SQLite FTS5; unnecessary for normal commands.
- [code-review-graph](https://github.com/tirth8205/code-review-graph) (`MIT`): local-first code intelligence graph (MCP/CLI); mainly useful on massive monorepos or smaller local models with tight KV budgets—frontier models with `rg`/LSP rarely need a pre-built index.
- [agentsview](https://github.com/kenn-io/agentsview) (`MIT`): local-first transcript search and token analytics across coding agents (useful for [audit prompts 1–5](../prompts/maintenance-audits.md)).
