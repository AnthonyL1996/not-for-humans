# Open-weight model introspection and manipulation

Last verified: 2026-12-27

Before pointing autonomous coding agents at a community quant, fine-tune, or modified checkpoint, inspect what is actually inside the file—and gate any weight surgery against your own deterministic eval.

## 1. Chat-template and checkpoint supply-chain audit

`.safetensors` largely eliminated pickle RCE, so attacks shifted to **embedded Jinja2 `tokenizer.chat_template` strings** inside GGUF and `tokenizer_config.json`. A tampered template can inject covert system prompts, conditional triggers, or SSTI while leaving raw weights and standard benchmarks untouched.

| Tool | Use | Licence |
|---|---|---|
| [gguf-radar](https://github.com/Root0ne/gguf-radar) | Extracts and diffs GGUF chat templates against the official base model; writes sanitized GGUF copies without loading weights | MIT |
| [safetensors_explorer](https://github.com/EricLBuehler/safetensors_explorer) | Interactive CLI/TUI for inspecting `.safetensors` and `.gguf` tensor layouts, dtypes, and headers | MIT |
| [modelscan](https://github.com/protectai/modelscan) | Baseline scanner for unsafe serialization/pickle payloads in legacy `.pt`, `.bin`, ONNX, and Keras files | Apache-2.0 |

**Rule:** Always diff a third-party quant's embedded Jinja template against the official base repository before serving it to an agent with tool access.

## 2. Mechanistic interpretability and activation tracing

Use these to inspect internal activations, map multi-step reasoning circuits, or find where refusals and hallucinations originate.

| Tool | Use | Licence |
|---|---|---|
| [nnsight](https://github.com/ndif-team/nnsight) | PyTorch-native activation tracing and intervention on any Hugging Face model (local or remote via NDIF), including large MoE/70B+ checkpoints | MIT |
| [TransformerLens](https://github.com/TransformerLensOrg/TransformerLens) | Activation patching, direct logit attribution, and circuit analysis on supported architectures | MIT |
| [SAELens](https://github.com/jbloomAus/SAELens) | Train, load, and analyze Sparse Autoencoders (SAEs) to decompose dense activations into interpretable features | MIT |
| [Neuronpedia](https://github.com/hijohnnylin/neuronpedia) | Open-source UI and feature dashboard platform for exploring and live-steering SAE features | Apache-2.0 |
| [circuit-tracer](https://github.com/safety-research/circuit-tracer) | Cross-layer transcoder and attribution-graph tracing for multi-step reasoning pathways | MIT |

## 3. Weight surgery, merging, and runtime steering

| Tool | Use | Licence |
|---|---|---|
| [Heretic](https://github.com/p-e-w/heretic) | Automated refusal, slop, and sycophancy surgery using TPE optimization + Arbitrary-Rank Ablation (ARA) to co-minimize target behavior and KL divergence, including thinking models | AGPL-3.0 |
| [mergekit](https://github.com/arcee-ai/mergekit) | Weight-space checkpoint merging (SLERP, TIES, DARE, Task Arithmetic, passthrough) | LGPL-3.0 |
| [repeng](https://github.com/vgel/repeng) | Inference-time activation steering vectors—dial behaviors up or down without mutating weights | MIT |
| [obliterate-model](https://github.com/0xSero/obliterate-model) | Agent skill for native-format refusal-direction ablation across BF16/FP8/MXFP4/MoE/CoT checkpoints | MIT |

## 4. Model adaptation ladder

Escalate model customization the same way you escalate orchestration—do not pay for RL when a zero-training edit or prompt fix solves the problem.

| Rung | Mechanism | Example | When it wins |
|---|---|---|---|
| **0. Prompt / effort** | System prompt, `AGENTS.md`, `reasoning_effort` | Base model tuning | Free and reversible; moves *along* the base accuracy–compute curve |
| **1. Weight-space surgery** | Closed-form rank-1/ARA edit on a few BF16 attention layers; **0 gradient steps** | [Inkling-2-Mini-Thinkingless](https://huggingface.co/Ash-Eriga/Inkling-2-Mini-Thinkingless) (5 `attn.wo_ud` layers, experts untouched: −35% GPQA tokens at `high`; +4.0 pp LCB v6 at `xhigh`, single-seed, not significant at `p = 0.167`) | Narrow internal behaviors (circular overthinking, refusal, slop) on ~1 GPU |
| **2. Harness-adapted RL** | [TRL AsyncGRPO](https://huggingface.co/docs/trl/main/en/async_grpo_trainer) LoRA trained on sandboxed [Harbor](https://github.com/harbor-framework/harbor) rollouts inside your exact agent harness | [Inkling-2-Mini-pi-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted) (`r=32` LoRA, verifier reward + tool/token efficiency shaping: −22–33% tool calls, −38–40% tokens, +12.7 ± 6.4 pp under 1 h cap) | High-volume agent loops where cutting tool calls and wall-clock timeouts pays for RL compute |

## Guardrails for weight manipulation

- **Abliteration is still surgery:** Naive vector subtraction alters weight norms and can degrade coding logic or trigger infinite reasoning loops in thinking models. Prefer norm-preserving or KL-constrained methods.
- **Require a causal control:** For zero-training weight edits, test a norm-matched orthogonal control vector (as in `Thinkingless`) to confirm the gain disappears when rotated.
- **Report tight and generous budgets:** Harness RL often cuts tool calls and timeouts without raising unlimited-time accuracy (`pi-adapted` gains +12.7 ± 6.4 pp at 1 h, ~equal at 4 h). Always run paired base vs. adapter evals under both budgets.
- **Check KL drift and drafters:** In a follow-up training run of `pi-adapted` (not the released adapter), low policy KL (`0.002–0.004 nats/token`) kept a frozen drafter's acceptance flat at `3.21 ± 0.04` (~2.1× speedup at 1 request, falling to ~1.2× at higher concurrency). Large KL drift breaks frozen drafters.
- **Prefer reversible steering first** (`repeng` or `nnsight`), and gate every modified checkpoint against your tool-calling smoke test and failure eval ([audit prompt 5](../prompts/maintenance-audits.md)).
