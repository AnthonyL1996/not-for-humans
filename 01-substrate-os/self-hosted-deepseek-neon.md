# Self-hosted models and database branches

Last verified: 2026-12-28

## Hardware tiers

Match the model and precision to your GPUs before planning worker counts. Worker counts, context sizes and memory headroom below are our estimates, not measurements.

| Tier | Hardware | Precision | Realistic agentic models | Concurrency |
|---|---|---|---|---|
| Consumer | 1–2x 24–48 GB GPUs | 4-bit (AWQ/GPTQ/GGUF) or BF16 (smaller) | [Qwen3-Coder-30B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct) (~16–20 GB at 4-bit; 3B active) | 1–2 workers, 32k–64k ctx |
| Mid-tier server | **4x A100 80GB** (320 GB VRAM, Ampere `sm_80`) | **BF16** or **W4A16/AWQ** (Marlin); **no native FP8** | 30B–70B dense/MoE in BF16 (huge KV cache), or 4-bit quantized 120B–250B+ MoE | 4–12+ workers (model-dependent) |
| Datacenter | Hopper/Blackwell (H100/H200/GB200) | Native FP8 | [DeepSeek-V4-Flash-0731](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731) (167 GB; ~200 GB min VRAM) or [V4.1-Flash-1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) (510 GB; ~614 GB est. from 1017 recipe) | Benchmark with your ctx length |

### 4x A100 80GB (`sm_80`) capabilities and caveats

- **No FP8 compute:** Ampere (`sm_80`) has no FP8 W8A8 support in vLLM. Some FP8 checkpoints can still run with weight-only kernels (Marlin), so test yours. The DeepSeek-V4-Flash recipe does not list A100.
- **High-concurrency sweet spot:** Running a 30B-class MoE model like `Qwen3-Coder-30B-A3B-Instruct` in BF16 across `TP=4` uses roughly 60 GB for weights, leaving roughly 220 GB for KV cache. That should allow several parallel worktrees; the template caps context at 65,536, so raise `MAX_MODEL_LEN` only after measuring.
- **Larger models on 4x A100:** Models like `Qwen3-Coder-480B-A35B-Instruct` (~960 GB BF16, ~480 GB FP8) still exceed 320 GB even at FP8 and need 8x 80GB GPUs or aggressive 4-bit quantization with tight KV-cache headroom.
- **Council / hybrid routing:** Keep local 4x A100 workers on the high-volume inner loop (editing, test fixing, linting) and route only low-volume design or council reviews to a second model family or external frontier API.

## Self-hosted inference stack

- **Engine:** Use [vLLM](https://docs.vllm.ai/) or SGLang for parallel agents. In [one H100 benchmark](https://winder.ai/vllm-vs-ollama-vs-sglang-llm-inference-comparison/) on a 27B model at 10 concurrent requests, output tokens/s were: SGLang 627, vLLM 589, llama.cpp 138, Ollama 33 (FP8 for the first two, Q8_0 GGUF for the others).
- **Prefix caching (`--enable-prefix-caching`):** Essential for coding agents that resend the same system prompt, `AGENTS.md`, and repo files every turn ([vLLM APC docs](https://docs.vllm.ai/en/latest/features/automatic_prefix_caching/)).
- **Chunked prefill (`--enable-chunked-prefill`):** Prevents one agent ingesting a large file from stalling short tool calls from other workers.
- **Tool-call parser verification:** Always run a smoke test of tool calling (`--enable-auto-tool-choice` + model-specific `--tool-call-parser`) on your exact engine version before running multi-step loops.
- **Speculative decoding (base & LoRAs):** Parallel drafters like [DSpine / DSpine2](https://github.com/Tencent/DSpine) (`Apache-2.0`, except listed third-party components; native in vLLM, SGLang, and MLX, with checkpoints for Qwen3/4, DeepSeek-V4.1-Flash, and GLM-5.3-Flash) cut single-stream and low-concurrency latency without changing outputs—note its SGLang examples use Hopper `fa3`, so use Ampere-compatible attention on A100s. In a follow-up training run of [Inkling-2-Mini-pi-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted) (not the released adapter), tiny policy KL (`0.002–0.004 nats/token`) kept a frozen drafter's acceptance flat at `3.21 ± 0.04`, giving ~2.1× faster generation at 1 request (falling to ~1.2× under higher concurrency) without co-training the drafter.
- **Single-stream & MoE offload:** `llama.cpp` is competitive for one stream; [colibri](https://github.com/JustVugg/colibri) (`Apache-2.0`) and [ktransformers](https://github.com/kvcache-ai/ktransformers) (`Apache-2.0`) stream large MoE experts across GPU, RAM, and NVMe when weights exceed VRAM.
- **Consumer recipes & benchmarking:** [club-3090](https://github.com/noonghunna/club-3090) (`Apache-2.0`) collects RTX 3090/4090/5090 serving recipes; [vllm-benchmark-suite](https://github.com/notaDestroyer/vllm-benchmark-suite) (`MIT`) measures vLLM throughput with GPU telemetry before you pick worker caps.

Templates: [4x A100 80GB compose](../templates/docker-compose.vllm-4xa100.yml) | [Hopper/Blackwell DeepSeek compose](../templates/docker-compose.vllm-agent.yml).

## Database branch per worktree

- **Neon Cloud:** [Neon](https://neon.com/guides/git-worktrees-neon-branching) can create a branch from a `post-checkout` hook so each worker runs migrations in isolation ([Neon hook template](../templates/neon-branch-hook.sh)). The hook defaults to `--schema-only`, which counts against the plan's root-branch allowance—delete branches when removing worktrees.
- **Fully local Postgres:** Neon's [local control plane](https://github.com/neondatabase/neon/blob/main/control_plane/README.md) is documented as unsuitable for production. For a zero-cloud stack, clone a local Postgres template database per worktree with `createdb -T` ([local Postgres hook template](../templates/postgres-worktree-hook.sh)), or use [PGlite](https://github.com/electric-sql/pglite) (`Apache-2.0`) for embeddable in-process Postgres in unit tests.

## Moving from a cloud agent service

[Claude Code Projects](https://code.claude.com/docs/en/projects) runs a coordinator with parallel threads. Before replacing it, list what you rely on (shared memory, parallel sessions, GitHub integration), build an eval from your own history, and move one workload at a time.
