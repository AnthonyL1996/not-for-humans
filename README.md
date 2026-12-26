# not-for-humans

An agentic engineering playbook for humans and the coding agents they run.

Most engineering environments are tuned for human taste: custom shells, interactive permission prompts, long prose docs, and manual code review. Coding agents fail in those environments. This playbook flips the default—design the **machine**, the **verification loop**, and the **orchestration** around how LLMs actually behave, then let humans review *proof of correctness* instead of raw diffs.

Last verified: 2026-12-26. Versions, licences, and model sizes go stale fast; check the linked source before relying on one.

---

## 1. The Three-Layer Architecture

Fix the lower layer before scaling the one above it. Running parallel agents on a flaky environment or a weak verifier only multiplies unchecked slop.

```mermaid
flowchart BT
  subgraph L1["Layer 1: Substrate (Optimize for LLM Priors)"]
    S1["Plain Ubuntu + Bash"]
    S2["Disposable VM / microVM Sandbox"]
    S3["XFS reflink + Disk /tmp"]
    S4["Default-Deny Egress + Proxy Secrets"]
  end

  subgraph L2["Layer 2: Inner Loop (Deterministic Verification)"]
    I1["Clean Module Boundaries"]
    I2["Types & Steering Lint Rules"]
    I3["Tests, Contracts & Fuzzing"]
    I4["Verification Artifacts"]
  end

  subgraph L3["Layer 3: Outer Loop (Controlled Orchestration)"]
    O1["Builder + Fresh Verifier"]
    O2["Parallel Worktrees + DB Branches"]
    O3["Specialist Reviewers & Stop Rules"]
  end

  L1 --> L2 --> L3
```

- **Layer 1 (Substrate):** Give agents a boring, isolated Linux machine they have strong training priors on. Keep secrets outside the sandbox, use copy-on-write worktrees, and give each parallel worker its own database branch.
- **Layer 2 (Inner Loop):** Make one agent reliable before running five. Push every recurring mistake down into deterministic checks (types, linters, contracts, property tests) rather than longer `AGENTS.md` prose.
- **Layer 3 (Outer Loop):** Add multi-agent coordination only when a task actually decomposes. Measure accepted changes per unit of cost, not raw PR volume.

---

## 2. Why Verification Beats Prompting

From Lauren Tan's [All Code Is Slop (Except Mine)](https://ai.engineer/talks/O_zcc6Xl12g-all-code-is-slop-except-mine): agents copy whatever patterns already exist in your repository. Put guardrails in the widest, most mechanical layer available—not in prose.

```mermaid
flowchart TD
  A["1. Codebase & API Design (Most Trusted)<br/>Clear boundaries, one obvious pattern, dead code deleted"] --> B["2. Static & Mechanical Checks<br/>Strict types, dependency linters, lint errors as steering prompts"]
  B --> C["3. Runtime & Formal Verification<br/>Verification CLIs, Hypothesis fuzzing, Pandera/Pydantic contracts"]
  C --> D["4. Prose Rules (Least Trusted)<br/>Short AGENTS.md only for what cannot be inferred"]
```

A [2026 study](https://arxiv.org/abs/2602.11988) found that repository context files did not generally raise task success while adding over 20% to inference cost. Keep `AGENTS.md` short and spend tokens on verification artifacts (screenshots, before/after benchmarks, test logs, data-contract reports).

---

## 3. When to Scale Up (and When to Stop)

Multi-agent setups carry a real coordination tax: [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system) reports single agents use ~4x the tokens of chat and multi-agent systems ~15x, while [Kim et al.](https://arxiv.org/abs/2512.08296) measured multi-agent gains from +80.8% on decomposable work down to -70% on sequential planning.

```mermaid
flowchart LR
  Start["New Task"] --> Q1{"Objective check<br/>exists?"}
  Q1 -- "No (matter of taste)" --> Skip["Do it yourself<br/>or single chat"]
  Q1 -- "Yes" --> Q2{"Simple, single<br/>module?"}
  Q2 -- "Yes" --> One["1. Single Thread<br/>(~4x chat tokens)"]
  Q2 -- "No" --> Q3{"Major architecture<br/>or high stakes?"}
  Q3 -- "Yes" --> Loop["4. Combined Loop<br/>Multi-model council → Build/Verify → Reviewers"]
  Q3 -- "No" --> Q4{"Cleanly separable<br/>modules or sweep?"}
  Q4 -- "Yes" --> Par["3. Parallel Lanes or<br/>Best of N + Evals"]
  Q4 -- "No (coupled)" --> BV["2. Builder + Fresh<br/>Verifier (Default)"]
```

---

## 4. Self-Hosted Inference: Why Engine & Hardware Matter

Parallel agents stall quickly on single-stream serving engines. In [one H100 benchmark](https://winder.ai/vllm-vs-ollama-vs-sglang-llm-inference-comparison/) on a 27B model at 10 concurrent requests (FP8 for SGLang/vLLM, Q8_0 GGUF for llama.cpp/Ollama), aggregate output throughput differed by nearly 20x across serving engine and quantization choices:

```mermaid
xychart-beta
    title "Parallel Output Throughput (27B model, 10 concurrent requests, H100)"
    x-axis ["SGLang (FP8)", "vLLM (FP8)", "llama.cpp (Q8_0)", "Ollama (Q8_0)"]
    y-axis "Output tokens / sec" 0 --> 700
    bar [627, 589, 138, 33]
```

Match your model and precision to your GPUs (full details in [self-hosting guide](01-substrate-os/self-hosted-deepseek-neon.md)):

| Tier | Hardware | Precision | Sweet Spot |
|---|---|---|---|
| **Consumer** | 1–2x 24–48 GB GPUs | 4-bit (AWQ/GPTQ/GGUF) | 1–2 workers, 32k–64k ctx (`Qwen3-Coder-30B-A3B`) |
| **Mid-tier server** | **4x A100 80GB** (320 GB, Ampere) | **BF16** or **4-bit W4A16** (no native FP8) | High-concurrency 30B BF16 (~230+ GB KV cache), 70B BF16, or 4-bit 120B–250B+ MoE |
| **Datacenter** | Hopper/Blackwell (H100/H200/GB200) | Native FP8 | DeepSeek-V4-Flash (~200 GB min) / V4.1-Flash (~614 GB est.) |

---

## 5. Playbook Map

| Layer | Pages |
|---|---|
| **Substrate** | [OS design](01-substrate-os/llm-prior-os-design.md), [t3os vs CubeSandbox](01-substrate-os/t3os-vs-cubesandbox.md), [security](01-substrate-os/security.md), [self-hosting & DB branches](01-substrate-os/self-hosted-deepseek-neon.md) |
| **Inner loop** | [Inverted pyramid](02-inner-loop-verification/inverted-pyramid-of-trust.md), [verification artifacts](02-inner-loop-verification/verification-artifacts.md), [domain guardrails](02-inner-loop-verification/domain-guardrails.md), [context management](02-inner-loop-verification/context-management.md) |
| **Outer loop** | [7 patterns](03-outer-loop-orchestration/7-orchestration-patterns.md), [escalation ladder](03-outer-loop-orchestration/coordination-tax-ladder.md), [verbatim delegation](03-outer-loop-orchestration/verbatim-delegation.md), [stop rules](03-outer-loop-orchestration/loops-and-stop-rules.md), [when not to use agents](03-outer-loop-orchestration/when-not-to-use-agents.md) |
| **Workflows** | [Software](04-workflows/software-development.md), [research](04-workflows/research.md), [LLM evals](04-workflows/llm-analysis-and-evals.md), [data science](04-workflows/data-science.md) |
| **Tools** | [Orchestrators](05-tools-and-frameworks/orchestrators.md), [durable runtimes](05-tools-and-frameworks/durable-runtimes.md), [data & eval tools](05-tools-and-frameworks/data-and-eval-tools.md) |
| **Reuse** | [Audit prompts](prompts/maintenance-audits.md), [local model notes](prompts/local-model-adaptations.md), [templates](templates/) |

**For agents:** start at [llms.txt](llms.txt).

---

## Getting Started

1. **Preserve history:** Keep agent transcripts for at least 6 months ([audit prompt 1](prompts/maintenance-audits.md)).
2. **Build your own eval:** Turn recurring agent failures into a deterministic eval ([audit prompt 5](prompts/maintenance-audits.md)).
3. **Baseline before migrating:** Run that eval on your current model before switching to a local stack.
4. **Isolate the substrate:** Stand up a disposable dev VM and add per-worktree DB branching ([Neon](templates/neon-branch-hook.sh) or [local Postgres](templates/postgres-worktree-hook.sh)).
5. **Scale deliberately:** Add parallel workers only after your single-agent loop is reliable.

---

## Licence

- **Documentation and prose:** [MIT + NO CLAUDE (MITNC-1.0)](LICENSE), from [the-shop/mitnc](https://github.com/the-shop/mitnc). MIT-style terms for everyone except Anthropic; source-available, not OSI open source.
- **Templates (`templates/`):** [MIT License](templates/LICENSE), so scripts and compose files can be copied into any repository without downstream licence friction.

Neither licence covers the third-party works linked from this repository.
