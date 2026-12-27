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

## Guardrails for weight manipulation

- **Abliteration is still surgery:** Naive vector subtraction alters weight norms and can degrade coding logic or trigger infinite reasoning loops in thinking models. Prefer norm-preserving or KL-constrained methods.
- **Prefer reversible steering first:** If you only need tone, verbosity, or refusal adjustments, test runtime steering (`repeng` or `nnsight`) before burning edits into weights.
- **Gate every modified checkpoint:** Run your tool-calling smoke test and personal failure eval ([audit prompt 5](../prompts/maintenance-audits.md)) before and after surgery; reject any checkpoint whose coding accuracy or tool-call reliability drops.
