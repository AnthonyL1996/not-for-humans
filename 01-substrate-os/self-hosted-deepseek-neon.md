# Self-hosted models and database branches

Last verified: 2026-12-26

## Hardware first

Current DeepSeek models do not fit one or two consumer GPUs.

| Model | Download | Minimum in the vLLM recipe |
|---|---|---|
| [V4-Flash-0731](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731) | 167 GB | 200 GB VRAM |
| [V4.1-Flash-1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) | 510 GB | not listed yet; the same-size 1017 checkpoint is listed at about 614 GB VRAM, less with host-memory offload |

The minimum is the recipe's estimate (weights × 1.2), not a tested load, and leaves little room for KV cache. We found no published measurement of it serving several agents at long context, so benchmark before planning worker counts. With less hardware, choose a smaller open-weight model, or call a hosted API and self-host only the agent environment.

## Serving

- [vLLM](https://recipes.vllm.ai/) or SGLang for parallel agents. In [one H100 benchmark](https://winder.ai/vllm-vs-ollama-vs-sglang-llm-inference-comparison/) on a 27B model at 10 concurrent requests output tokens/s were: SGLang 627, vLLM 589, llama.cpp 138, Ollama 33. Formats differed (FP8 for the first two, Q8_0 GGUF for the others).
- llama.cpp is competitive for a single stream and handles CPU/GPU offload. Which is faster depends on the model and format.
- Test tool calling with your exact model, engine version and parser flags before trusting an agent run.

Starting point: [compose file](../templates/docker-compose.vllm-agent.yml).

## Database branch per worktree

[Neon](https://neon.com/guides/git-worktrees-neon-branching) can create a branch from a `post-checkout` hook, so each worker runs migrations on its own copy. See the [hook template](../templates/neon-branch-hook.sh). Branch count is limited by plan, and branches need cleanup. The hook creates schema-only branches by default, which count against the plan's root-branch allowance.

This uses Neon Cloud. The engine is Apache-2.0, but the repository's [local control plane](https://github.com/neondatabase/neon/blob/main/control_plane/README.md) is documented as unsuitable for production. For a fully local stack, one plain Postgres database per worktree, created from a template database, covers most of the need.

## Moving from a cloud agent service

[Claude Code Projects](https://code.claude.com/docs/en/projects) runs a coordinator with parallel threads. Before replacing it, list what you rely on (shared memory, parallel sessions, GitHub integration), build an eval from your own history, and move one workload at a time.
