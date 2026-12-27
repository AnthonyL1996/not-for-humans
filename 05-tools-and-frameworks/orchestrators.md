# Coding orchestrators

Last verified: 2026-12-26. Inclusion is not an endorsement.

| Tool | What it is | Licence | Caveat |
|---|---|---|---|
| [LoopForge](https://github.com/Tencent/LoopForge) | Delivery workflows with agent nodes, deterministic script nodes, Docker sandboxes, human gates; DeepSeek Harness among its supported CLIs | MIT, except third-party components | Default install uses the host Docker socket |
| [Multica](https://github.com/multica-ai/multica) | Shared agent board with Postgres, local daemon and reusable skills | Apache-2.0 text with added conditions; `ee/` under separate terms | Commercial licence needed to host for others or embed; branding must stay |
| [OpenCode](https://github.com/anomalyco/opencode) | Terminal coding agent with subagents and skills; reads `AGENTS.md`, falls back to `CLAUDE.md` | MIT | |
| [t3code](https://github.com/pingdotgg/t3code) | Web/remote control plane for coding agents (companion to `t3os`) | MIT | |
| [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) | ~100-line minimal coding agent for CLI and GitHub issues | MIT | Good baseline before adopting a heavy harness |
| [vibe-kanban](https://github.com/BloopAI/vibe-kanban) | Kanban-style multi-agent orchestrator for local coding CLIs | Apache-2.0 | |
| [OpenHands](https://github.com/OpenHands/OpenHands) | Autonomous coding agent and sandboxed execution harness | MIT | Heavier runtime than a CLI wrapper |

## Watch out for weak-LLM-era wrappers

Avoid tools designed as crutches for weaker 2023–2024 models: bloated prompt packs, rigid state-machine rails, and lossy CLI output compressors often fight modern models' native planning and tool use. Start with a minimal harness and add middleware only when your eval shows a real gain.
