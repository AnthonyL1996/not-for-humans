# Context management

Last verified: 2026-12-26

Across 18 models, performance became less reliable as input grew, even on simple tasks ([Chroma, Context Rot](https://www.trychroma.com/research/context-rot)). A large context window is a limit, not a target.

- Keep progress in files and Git, so a fresh session can resume.
- Give each subtask a fresh context.
- Pass artifacts (file paths, test output, diffs) between agents instead of transcripts.
- Verify with a fresh context that has not seen the builder's reasoning.
