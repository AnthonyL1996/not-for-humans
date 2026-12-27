# Coding orchestrators

Last verified: 2026-12-27. Inclusion is not an endorsement. `BloopAI/vibe-kanban` is sunsetting and has been removed.

## Four paradigms

| Paradigm | Tool | Licence | Isolation & local-model caveat |
|---|---|---|---|
| **Async Kanban / org board** | [Multica](https://github.com/multica-ai/multica) | Source-available (Apache-2.0 + no 3rd-party hosting + UI branding lock; `ee/` Interim Terms) | Go + Next.js + Postgres 17 + host daemon (31 CLIs, Compound Skills). [No built-in sandbox](https://github.com/multica-ai/multica/blob/main/apps/docs/content/docs/security-model.mdx) (`bypassPermissions` / `danger-full-access`)—wrap daemon in VM/container; set `DO_NOT_TRACK=1`. Indirect local models via `opencode`/`dsh`/`pi`. |
| **Async Kanban / org board** | [Paperclip](https://github.com/paperclipai/paperclip) | MIT | Postgres-backed org-chart, budget caps, and heartbeat adapters across external CLIs. |
| **Deterministic DAG + agents** | [LoopForge](https://github.com/Tencent/LoopForge) | MIT (with third-party notices) | Agent + Script + human-gate DAGs; base-URL support for `opencode`/`dsh`/`pi`. Default Compose mounts host Docker socket (trusted teams only). |
| **Deterministic DAG + agents** | [Windmill](https://github.com/windmill-labs/windmill) | AGPL-3.0 (build without `enterprise` flag; GHCR CE mixes proprietary) | Rust + Postgres + isolated worker sandboxes; native OpenAI/vLLM steps + zero-compute approval pauses. |
| **Worktree multiplexers** | [t3code](https://github.com/pingdotgg/t3code), [Orca](https://github.com/stablyai/orca) | MIT (`t3code` requires rebranding forks) | Local/remote Git worktrees + mobile approval; no container sandbox by default; indirect local models via `opencode`/`pi`. |
| **Minimal / sandboxed harnesses** | [OpenCode](https://github.com/anomalyco/opencode), [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent), [OpenHands](https://github.com/OpenHands/OpenHands) | MIT | **Best for local vLLM/SGLang.** `mini-swe-agent` is bash-only (avoids JSON tool-call schema failures) and runs in `bwrap`/Podman/Docker; `OpenHands` adds Docker/K8s sandboxes. |

## Pick by actual need

- **Batch refactors or evals on your own GPU box:** a shell script + `git worktree` + `mini-swe-agent` or `OpenCode` beats every full-stack control plane.
- **Solo/pair dev multiplexing 2–6 worktrees:** `t3code` or `Orca` (lighter than running a Postgres control plane for solo work).
- **Team pooling shared CLI subscriptions:** `Multica` (inside a hardened VM) or `Paperclip` (if you need pure MIT and cost caps).
- **Repeatable CI-like delivery with human gates:** `LoopForge` (coding DAGs) or `Windmill` (general DAGs + strong worker sandboxing).

## Watch out for weak-LLM-era wrappers

Avoid crutches built for weaker 2023–2024 models: bloated prompt packs, rigid state-machine rails, and lossy CLI output compressors often fight modern models' native planning and tool use. Start minimal and add middleware only when your eval shows a real gain.
