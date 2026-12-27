# not-for-humans

**An agentic engineering playbook built for how LLMs actually behave—not for how humans like to configure their laptops.**

Most dev setups are full of human taste: bespoke shells, interactive permission dialogs, sprawling prose wikis, and line-by-line diff review. Coding agents trip over all of it. This playbook flips the default—give agents a boring Linux substrate, make verification mechanical, and let humans review *proof of correctness* instead of raw diffs.

Last verified: 2026-12-27. Versions, licences, and model sizes go stale fast; check the linked source before relying on one.

---

## 1. The stack

Fix the lower layer before scaling the one above it. Parallel agents on a flaky machine or a weak verifier don't ship faster—they just manufacture unchecked slop at 5× speed.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/three-layers-dark.svg">
  <img alt="The agentic stack: Compute and State, Boring Linux Substrate, Deterministic Inner Loop Verification, and Outer Loop Orchestration" src="assets/diagrams/three-layers-light.svg" width="100%">
</picture>

- **Layer 1 (Substrate):** Plain Ubuntu + Bash inside a disposable VM or microVM sandbox. Keep secrets outside the sandbox (injected by an egress proxy), use copy-on-write worktrees, and give every parallel worker its own database branch.
- **Layer 2 (Inner Loop — Focal):** Make *one* agent reliable before running five. Turn every recurring mistake into deterministic checks (strict types, steering lints, contracts, fuzzers) rather than longer `AGENTS.md` prose.
- **Layer 3 (Outer Loop):** Add multi-agent coordination only when a task cleanly decomposes. Measure accepted changes per unit of cost, not raw PR volume.

---

## 2. Why Verification Beats Prompting

From Lauren Tan's [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine): agents imitate whatever patterns already live in your codebase—including the bad ones. Put guardrails in the widest, most mechanical layer available.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/inverted-pyramid-dark.svg">
  <img alt="The Inverted Pyramid of Trust: Codebase and API Design at the wide top, down through Static Checks, Runtime Verification, to Prose Rules at the narrow apex" src="assets/diagrams/inverted-pyramid-light.svg" width="100%">
</picture>

A [2026 study](https://arxiv.org/abs/2602.11988) found that repository context files did not generally raise task success while adding over 20% to inference cost. Keep `AGENTS.md` short and invest in mechanical checks ([stack guardrails](02-inner-loop-verification/stack-guardrails.md) for JVM/Spring Boot, JS/React, and IaC/Dagger) plus [verification artifacts](02-inner-loop-verification/verification-artifacts.md) (screenshots, before/after benchmarks, test logs, data-contract reports).

---

## 3. When to Scale Up (and When to Skip the Loop)

Multi-agent setups carry a steep coordination tax: [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system) reports single agents use ~4× the tokens of chat and multi-agent systems ~15×, while [Kim et al.](https://arxiv.org/abs/2512.08296) measured multi-agent gains from +80.8% on decomposable work down to −70% on sequential planning.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/escalation-ladder-dark.svg">
  <img alt="Orchestration Escalation Ladder decision flowchart routing tasks to skip, single thread, parallel lanes, or the default builder plus fresh verifier loop" src="assets/diagrams/escalation-ladder-light.svg" width="100%">
</picture>

---

## 4. Self-Hosted Inference: Engine & Hardware Reality

Serving engines differ widely under parallel load. In [one H100 benchmark](https://winder.ai/vllm-vs-ollama-vs-sglang-llm-inference-comparison/) on a 27B model at 10 concurrent requests, aggregate output throughput differed by ~19× between the best and worst setup. Engine and quantization both differed, Ollama served this model one request at a time, and results vary by model:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/inference-throughput-dark.svg">
  <img alt="Parallel Inference Throughput bar chart: SGLang 627, vLLM 589, llama.cpp 138, Ollama 33 output tokens per second" src="assets/diagrams/inference-throughput-light.svg" width="100%">
</picture>

Match your model and precision to your GPUs (full details in [self-hosting guide](01-substrate-os/self-hosted-deepseek-neon.md)):

| Tier | Hardware | Precision | Sweet Spot |
|---|---|---|---|
| **Consumer** | 1–2× 24–48 GB GPUs | 4-bit (AWQ/GPTQ/GGUF) | 1–2 workers, 32k–64k ctx (`Qwen3-Coder-30B-A3B`) |
| **Mid-tier server** | **4× A100 80GB** (320 GB, Ampere) | **BF16** or **4-bit W4A16** (no FP8 compute) | 30B BF16 with roughly 220 GB for KV cache (estimate), 70B BF16, or 4-bit 120B–250B+ MoE |
| **Datacenter** | Hopper/Blackwell (H100/H200/GB200) | Native FP8 | DeepSeek-V4-Flash (~200 GB min) / V4.1-Flash (~614 GB est.) |

---

## 5. Full-Stack Security & Defense in Depth

Prompts are not security boundaries. Enforce Rules of Engagement, network egress, and secrets in the substrate below the model—from GPU/CPU Confidential Computing and strict IOMMU up through microVMs, eBPF enforcement, and proof-by-reproduction audits.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/security-defense-in-depth-dark.svg">
  <img alt="Full-Stack Agentic Security and Defense in Depth: Hardware TEE, OS and MicroVM Isolation, External ROE Proxy and Deterministic Gates, and Authorized Red/Blue Loop" src="assets/diagrams/security-defense-in-depth-light.svg" width="100%">
</picture>

- **Authorized offensive & defensive loops:** [cybersecurity & pentesting](04-workflows/cybersecurity-and-pentesting.md) (hard ROE proxies, proof-by-reproduction, ATT&CK/ATLAS/OWASP `ASI01`–`ASI10`) and [OS & hardware security](01-substrate-os/os-and-hardware-security.md) (microVMs, eBPF/Tetragon, Ghidra+MCP, firmware, GPU TEE, IOMMU).
- **Beyond prompting:** [model introspection & adaptation](04-workflows/model-introspection.md) (chat-template audits, zero-training weight surgery vs. harness RL), [training data sources](04-workflows/training-data-sources.md) (verifier-backed RL & physical/RF sensing), and [integrations & protocols](05-tools-and-frameworks/integrations-and-protocols.md) (MCP vs. CLI, A2A, banking/brokers, dedicated agent inboxes).

---

## 6. Playbook Map

| Layer | Pages |
|---|---|
| **Substrate** | [OS design](01-substrate-os/llm-prior-os-design.md), [t3os vs CubeSandbox](01-substrate-os/t3os-vs-cubesandbox.md), [security](01-substrate-os/security.md), [OS & hardware security](01-substrate-os/os-and-hardware-security.md), [self-hosting & DB branches](01-substrate-os/self-hosted-deepseek-neon.md) |
| **Inner loop** | [Inverted pyramid](02-inner-loop-verification/inverted-pyramid-of-trust.md), [verification artifacts](02-inner-loop-verification/verification-artifacts.md), [domain guardrails](02-inner-loop-verification/domain-guardrails.md), [stack guardrails & fast CI](02-inner-loop-verification/stack-guardrails.md), [context management](02-inner-loop-verification/context-management.md) |
| **Outer loop** | [7 patterns](03-outer-loop-orchestration/7-orchestration-patterns.md), [escalation ladder](03-outer-loop-orchestration/coordination-tax-ladder.md), [running parallel agents](03-outer-loop-orchestration/running-parallel-agents.md), [verbatim delegation](03-outer-loop-orchestration/verbatim-delegation.md), [stop rules](03-outer-loop-orchestration/loops-and-stop-rules.md), [when not to use agents](03-outer-loop-orchestration/when-not-to-use-agents.md) |
| **Workflows** | [Software](04-workflows/software-development.md), [research](04-workflows/research.md), [LLM evals](04-workflows/llm-analysis-and-evals.md), [data science](04-workflows/data-science.md), [model introspection](04-workflows/model-introspection.md), [cybersecurity & pentesting](04-workflows/cybersecurity-and-pentesting.md), [training data sources](04-workflows/training-data-sources.md) |
| **Tools** | [Orchestrators](05-tools-and-frameworks/orchestrators.md), [durable runtimes](05-tools-and-frameworks/durable-runtimes.md), [data & eval tools](05-tools-and-frameworks/data-and-eval-tools.md), [integrations & protocols](05-tools-and-frameworks/integrations-and-protocols.md) |
| **Reuse** | [Audit prompts](prompts/maintenance-audits.md), [local model notes](prompts/local-model-adaptations.md), [templates](templates/) |

**For agents:** start at [llms.txt](llms.txt).

---

## Getting Started

1. **Preserve history:** Keep agent transcripts for at least 6 months ([audit prompt 1](prompts/maintenance-audits.md)). They can hold secrets and customer data, so restrict access, scrub them and check your retention duties.
2. **Build your own eval:** Turn recurring agent failures into a deterministic eval ([audit prompt 5](prompts/maintenance-audits.md)).
3. **Baseline before migrating:** Run that eval on your current model before switching to a local stack.
4. **Isolate the substrate:** Stand up a disposable dev VM and add per-worktree DB branching ([Neon](templates/neon-branch-hook.sh) or [local Postgres](templates/postgres-worktree-hook.sh)).
5. **Scale deliberately:** Add parallel workers only after your single-agent loop is reliable.

---

## Licence

- **Everything outside `templates/`** (pages, code snippets inside them, `prompts/`, diagrams): [MIT + NO CLAUDE (MITNC-1.0)](LICENSE). Anthropic, its affiliates and anyone acting for them get no rights. Everyone else gets MIT-style rights, must keep the notice and Section 2 on copies and derivatives, and may not knowingly pass the work to an excluded party. Using it with your own tools, including Claude, for your own purposes is allowed (Section 2(c)). Source-available, not OSI open source.
- **`templates/`:** [MIT](templates/LICENSE).

The text is [version 1.0 from the-shop/mitnc](https://github.com/the-shop/mitnc/blob/v1.1/versions/MITNC-1.0/LICENSE); upstream has since moved to 1.1, and this repository stays on 1.0. Diagrams follow the [diagram-design](https://github.com/cathrynlavery/diagram-design) editorial system. Neither licence covers the third-party works linked from this repository.
