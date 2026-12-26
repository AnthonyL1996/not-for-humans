# Coding orchestrators

Last verified: 2026-12-26. Inclusion is not an endorsement.

| Tool | What it is | Licence | Caveat |
|---|---|---|---|
| [LoopForge](https://github.com/Tencent/LoopForge) | Delivery workflows with agent nodes, deterministic script nodes, Docker sandboxes, human gates; DeepSeek Harness among its supported CLIs | MIT, except third-party components | Default install uses the host Docker socket |
| [cdesktop](https://github.com/cdesktop-ai/cdesktop) | Browser UI (`npx cdesktop`) with DeepSeek preset, agent teams, routines, optional worktrees | Apache-2.0 | Last commit May 2026 |
| [Multica](https://github.com/multica-ai/multica) | Shared agent board with Postgres, local daemon and reusable skills | Apache-2.0 text with added conditions; `ee/` under separate terms | Commercial licence needed to host for others or embed; branding must stay |
| [OpenCode](https://github.com/anomalyco/opencode) | Terminal coding agent with subagents and skills; reads `AGENTS.md`, falls back to `CLAUDE.md` | MIT | |
| [oh-my-openagent](https://github.com/code-yeongyu/oh-my-openagent) | Coding agent (`omo`), formerly the OpenCode add-on `oh-my-opencode` | Sustainable Use License | Source-available, not open source |
| [t3code](https://github.com/pingdotgg/t3code) | Web/remote control plane for coding agents (companion to `t3os`) | MIT | |
| [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) | ~100-line minimal coding agent for CLI and GitHub issues | MIT | Good baseline before adopting a heavy harness |
| [vibe-kanban](https://github.com/BloopAI/vibe-kanban) | Kanban-style multi-agent orchestrator for local coding CLIs | Apache-2.0 | Its README says it is sunsetting |
| [OpenHands](https://github.com/OpenHands/OpenHands) | Autonomous coding agent and sandboxed execution harness | MIT | Heavier runtime than a CLI wrapper |
